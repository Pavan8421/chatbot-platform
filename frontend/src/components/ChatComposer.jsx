import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Send } from 'lucide-react'
import { sendChat } from '@/api/chat'
import { getPrompt } from '@/api/prompts'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/utils/cn'

const OPTIMISTIC_PREFIX = 'optimistic-'

const DEFAULT_MODELS = ['gpt-4o-mini', 'gpt-4o', 'gpt-4.1-mini', 'gpt-4.1']

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join(', ')
  }
  return error?.message || 'Something went wrong'
}

function ensureMessagePages(oldData) {
  if (oldData?.pages?.length) return oldData
  return {
    pages: [{ items: [], next_cursor: null, has_more: false }],
    pageParams: [undefined],
  }
}

function mapLastPageItems(oldData, mapItems) {
  const base = ensureMessagePages(oldData)
  const pages = base.pages.map((page, index) => {
    if (index !== base.pages.length - 1) return page
    return { ...page, items: mapItems(page.items) }
  })
  return { ...base, pages }
}

function appendOptimisticUserMessage(oldData, optimisticMessage) {
  return mapLastPageItems(oldData, (items) => [...items, optimisticMessage])
}

function finalizeChatMessages(oldData, optimisticId, userMessage, assistantMessage) {
  return mapLastPageItems(oldData, (items) => {
    const withoutOptimistic = items.filter((item) => item.id !== optimisticId)
    return [...withoutOptimistic, userMessage, assistantMessage]
  })
}

function removeOptimisticMessage(oldData, optimisticId) {
  if (!oldData?.pages?.length) return oldData
  return mapLastPageItems(oldData, (items) =>
    items.filter((item) => item.id !== optimisticId),
  )
}

export function ChatComposer({ conversationId, projectId, onPendingChange }) {
  const queryClient = useQueryClient()
  const [content, setContent] = useState('')
  const [model, setModel] = useState('gpt-4o-mini')
  const [error, setError] = useState('')

  const { data: prompt } = useQuery({
    queryKey: ['projects', projectId, 'prompt'],
    queryFn: () => getPrompt(projectId),
    enabled: Boolean(projectId),
  })

  useEffect(() => {
    if (prompt?.model) {
      setModel(prompt.model)
    }
  }, [prompt?.model])

  const modelOptions = useMemo(() => {
    const options = [...DEFAULT_MODELS]
    if (prompt?.model && !options.includes(prompt.model)) {
      options.unshift(prompt.model)
    }
    if (model && !options.includes(model)) {
      options.unshift(model)
    }
    return options
  }, [prompt?.model, model])

  const chatMutation = useMutation({
    mutationFn: ({ text, model: selectedModel }) =>
      sendChat(conversationId, { content: text, model: selectedModel }),
    onMutate: async ({ text, optimisticId }) => {
      setError('')
      onPendingChange?.(true)

      await queryClient.cancelQueries({
        queryKey: ['conversations', conversationId, 'messages'],
      })

      const previous = queryClient.getQueryData([
        'conversations',
        conversationId,
        'messages',
      ])

      const optimisticMessage = {
        id: optimisticId,
        conversation_id: conversationId,
        role: 'user',
        content: text,
        token_usage: null,
        created_at: new Date().toISOString(),
      }

      queryClient.setQueryData(
        ['conversations', conversationId, 'messages'],
        (old) => appendOptimisticUserMessage(old, optimisticMessage),
      )

      setContent('')
      return { previous, optimisticId, text }
    },
    onSuccess: (data, _variables, context) => {
      queryClient.setQueryData(
        ['conversations', conversationId, 'messages'],
        (old) =>
          finalizeChatMessages(
            old,
            context.optimisticId,
            data.user_message,
            data.assistant_message,
          ),
      )
      setError('')
    },
    onError: (err, _variables, context) => {
      if (context?.optimisticId) {
        queryClient.setQueryData(
          ['conversations', conversationId, 'messages'],
          (old) => removeOptimisticMessage(old, context.optimisticId),
        )
      }
      if (context?.text) {
        setContent(context.text)
      }
      setError(getErrorMessage(err))
    },
    onSettled: () => {
      onPendingChange?.(false)
    },
  })

  function handleSubmit(event) {
    event.preventDefault()
    const text = content.trim()
    const selectedModel = model.trim()
    if (!text || !selectedModel || chatMutation.isPending) return
    chatMutation.mutate({
      text,
      model: selectedModel,
      optimisticId: `${OPTIMISTIC_PREFIX}${crypto.randomUUID()}`,
    })
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      handleSubmit(event)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="border-t border-[var(--color-border)] px-5 py-4"
    >
      <div className="flex items-end gap-2">
        <Textarea
          value={content}
          onChange={(event) => setContent(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type a message…"
          rows={2}
          disabled={chatMutation.isPending}
          className="min-h-[2.75rem] max-h-40 flex-1 resize-y"
          aria-label="Message"
        />
        <select
          id="chat-model"
          value={model}
          onChange={(event) => setModel(event.target.value)}
          disabled={chatMutation.isPending}
          aria-label="Model"
          title="Model"
          className={cn(
            'h-10 shrink-0 rounded-md border border-[var(--color-border)] bg-[var(--color-card)] px-2 text-sm',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-ring)]',
            'disabled:cursor-not-allowed disabled:opacity-50',
          )}
        >
          {modelOptions.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
        <Button
          type="submit"
          disabled={chatMutation.isPending || !content.trim() || !model.trim()}
          className="h-10 shrink-0"
          aria-label="Send message"
        >
          <Send className="h-4 w-4" />
          {chatMutation.isPending ? 'Sending…' : 'Send'}
        </Button>
      </div>

      {error ? (
        <p className="mt-2 text-sm text-[var(--color-destructive)]" role="alert">
          {error}
        </p>
      ) : null}
    </form>
  )
}
