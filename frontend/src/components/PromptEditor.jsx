import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getPrompt, updatePrompt } from '@/api/prompts'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join(', ')
  }
  return error?.message || 'Something went wrong'
}

export function PromptEditor({ projectId }) {
  const queryClient = useQueryClient()
  const [systemPrompt, setSystemPrompt] = useState('')
  const [error, setError] = useState('')
  const [savedMessage, setSavedMessage] = useState('')

  const {
    data: prompt,
    isLoading,
    isError,
    error: loadError,
  } = useQuery({
    queryKey: ['projects', projectId, 'prompt'],
    queryFn: () => getPrompt(projectId),
    enabled: Boolean(projectId),
  })

  useEffect(() => {
    if (prompt) {
      setSystemPrompt(prompt.system_prompt ?? '')
    }
  }, [prompt])

  const saveMutation = useMutation({
    mutationFn: (payload) => updatePrompt(projectId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['projects', projectId, 'prompt'], updated)
      setError('')
      setSavedMessage('Prompt saved')
    },
    onError: (err) => {
      setSavedMessage('')
      setError(getErrorMessage(err))
    },
  })

  function handleSave(event) {
    event.preventDefault()
    setError('')
    setSavedMessage('')
    saveMutation.mutate({
      system_prompt: systemPrompt,
    })
  }

  if (isLoading) {
    return (
      <p className="text-sm text-[var(--color-muted-foreground)]">Loading prompt…</p>
    )
  }

  if (isError) {
    return (
      <p className="text-sm text-[var(--color-destructive)]" role="alert">
        {getErrorMessage(loadError)}
      </p>
    )
  }

  return (
    <form
      onSubmit={handleSave}
      className="space-y-4 rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-5"
    >
      <div>
        <h2 className="text-lg font-semibold tracking-tight">System prompt</h2>
        <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
          Instructions the agent follows for every conversation in this project.
          Choose the model in the chat composer when you send a message.
        </p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="system-prompt">Prompt</Label>
        <Textarea
          id="system-prompt"
          value={systemPrompt}
          onChange={(e) => setSystemPrompt(e.target.value)}
          placeholder="You are a helpful assistant for…"
        />
      </div>

      {error ? (
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {error}
        </p>
      ) : null}
      {savedMessage ? (
        <p className="text-sm text-[var(--color-primary)]" role="status">
          {savedMessage}
        </p>
      ) : null}

      <Button type="submit" disabled={saveMutation.isPending}>
        {saveMutation.isPending ? 'Saving…' : 'Save prompt'}
      </Button>
    </form>
  )
}
