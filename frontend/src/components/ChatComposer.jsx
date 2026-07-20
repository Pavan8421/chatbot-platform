import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Paperclip, Send, X } from 'lucide-react'
import { sendChat } from '@/api/chat'
import {
  deleteConversationFile,
  uploadConversationFile,
} from '@/api/files'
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
  const fileInputRef = useRef(null)
  const [content, setContent] = useState('')
  const [model, setModel] = useState('gpt-4o-mini')
  const [pendingFiles, setPendingFiles] = useState([])
  const [error, setError] = useState('')
  const [fileError, setFileError] = useState('')

  const { data: prompt } = useQuery({
    queryKey: ['projects', projectId, 'prompt'],
    queryFn: () => getPrompt(projectId),
    enabled: Boolean(projectId),
  })

  useEffect(() => {
    setContent('')
    setPendingFiles([])
    setError('')
    setFileError('')
  }, [conversationId])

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

  const uploadMutation = useMutation({
    mutationFn: (file) => uploadConversationFile(conversationId, file),
    onSuccess: (uploaded) => {
      setPendingFiles((current) => [
        ...current,
        {
          id: uploaded.id,
          filename: uploaded.filename,
          mime_type: uploaded.mime_type,
          size: uploaded.size,
        },
      ])
      setFileError('')
      if (fileInputRef.current) fileInputRef.current.value = ''
    },
    onError: (err) => {
      setFileError(getErrorMessage(err))
      if (fileInputRef.current) fileInputRef.current.value = ''
    },
  })

  const deleteFileMutation = useMutation({
    mutationFn: (fileId) => deleteConversationFile(conversationId, fileId),
    onSuccess: (_data, fileId) => {
      setPendingFiles((current) => current.filter((file) => file.id !== fileId))
      setFileError('')
    },
    onError: (err) => setFileError(getErrorMessage(err)),
  })

  const chatMutation = useMutation({
    mutationFn: ({ text, model: selectedModel, fileIds }) =>
      sendChat(conversationId, {
        content: text,
        model: selectedModel,
        fileIds,
      }),
    onMutate: async ({ text, optimisticId, files }) => {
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
        files,
      }

      queryClient.setQueryData(
        ['conversations', conversationId, 'messages'],
        (old) => appendOptimisticUserMessage(old, optimisticMessage),
      )

      setContent('')
      setPendingFiles([])
      return { previous, optimisticId, text, files }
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
      if (context?.files?.length) {
        setPendingFiles(context.files)
      }
      setError(getErrorMessage(err))
    },
    onSettled: () => {
      onPendingChange?.(false)
    },
  })

  const busy =
    chatMutation.isPending ||
    uploadMutation.isPending ||
    deleteFileMutation.isPending

  function handleSubmit(event) {
    event.preventDefault()
    const text = content.trim()
    const selectedModel = model.trim()
    if (!text || !selectedModel || chatMutation.isPending) return
    const files = [...pendingFiles]
    chatMutation.mutate({
      text,
      model: selectedModel,
      fileIds: files.map((file) => file.id),
      files,
      optimisticId: `${OPTIMISTIC_PREFIX}${crypto.randomUUID()}`,
    })
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      handleSubmit(event)
    }
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setFileError('')
    uploadMutation.mutate(file)
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="border-t border-[var(--color-border)] px-5 py-4"
    >
      {pendingFiles.length > 0 ? (
        <ul className="mb-3 flex flex-wrap gap-2">
          {pendingFiles.map((file) => (
            <li
              key={file.id}
              className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-[var(--color-border)] bg-[var(--color-muted)] px-2 py-1 text-xs"
            >
              <FileText className="h-3.5 w-3.5 shrink-0 text-[var(--color-muted-foreground)]" />
              <span className="truncate" title={file.filename}>
                {file.filename}
              </span>
              <button
                type="button"
                className="shrink-0 rounded p-0.5 text-[var(--color-muted-foreground)] hover:bg-[var(--color-card)] hover:text-[var(--color-destructive)] disabled:opacity-50"
                aria-label={`Remove ${file.filename}`}
                title="Remove"
                disabled={busy}
                onClick={() => deleteFileMutation.mutate(file.id)}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}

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
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          onChange={handleFileChange}
          disabled={busy}
        />
        <Button
          type="button"
          variant="outline"
          disabled={busy}
          className="h-10 w-10 shrink-0 p-0"
          aria-label="Attach file"
          title={uploadMutation.isPending ? 'Uploading…' : 'Attach file'}
          onClick={() => fileInputRef.current?.click()}
        >
          <Paperclip className="h-4 w-4" />
        </Button>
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

      {uploadMutation.isPending ? (
        <p className="mt-2 text-sm text-[var(--color-muted-foreground)]" role="status">
          Uploading file…
        </p>
      ) : null}

      {fileError ? (
        <p className="mt-2 text-sm text-[var(--color-destructive)]" role="alert">
          {fileError}
        </p>
      ) : null}

      {error ? (
        <p className="mt-2 text-sm text-[var(--color-destructive)]" role="alert">
          {error}
        </p>
      ) : null}
    </form>
  )
}
