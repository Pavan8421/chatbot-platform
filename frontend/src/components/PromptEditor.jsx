import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getPrompt, updatePrompt } from '@/api/prompts'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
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
  const [model, setModel] = useState('')
  const [temperature, setTemperature] = useState('0.7')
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
      setModel(prompt.model ?? '')
      setTemperature(String(prompt.temperature ?? 0.7))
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

    const temp = Number(temperature)
    if (Number.isNaN(temp) || temp < 0 || temp > 2) {
      setError('Temperature must be a number between 0 and 2')
      return
    }

    saveMutation.mutate({
      system_prompt: systemPrompt,
      model: model.trim(),
      temperature: temp,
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
          Instructions the agent follows for every conversation in this project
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

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="model">Model</Label>
          <Input
            id="model"
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder="gpt-4o-mini"
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="temperature">Temperature</Label>
          <Input
            id="temperature"
            type="number"
            min={0}
            max={2}
            step={0.1}
            value={temperature}
            onChange={(e) => setTemperature(e.target.value)}
            required
          />
        </div>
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
