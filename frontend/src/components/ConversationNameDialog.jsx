import { useEffect, useId, useState } from 'react'
import { Dialog } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export function ConversationNameDialog({
  open,
  mode = 'create',
  initialTitle = '',
  isPending = false,
  error = '',
  onClose,
  onSubmit,
}) {
  const inputId = useId()
  const [title, setTitle] = useState(initialTitle)
  const [localError, setLocalError] = useState('')

  const isRename = mode === 'rename'

  useEffect(() => {
    if (open) {
      setTitle(initialTitle)
      setLocalError('')
    }
  }, [open, initialTitle])

  function handleSubmit(event) {
    event.preventDefault()
    const trimmed = title.trim()

    if (isRename && !trimmed) {
      setLocalError('Title is required')
      return
    }

    if (isRename && trimmed === initialTitle.trim()) {
      onClose?.()
      return
    }

    setLocalError('')
    onSubmit?.(trimmed)
  }

  return (
    <Dialog
      open={open}
      onClose={isPending ? undefined : onClose}
      title={isRename ? 'Rename conversation' : 'New conversation'}
      description={
        isRename
          ? 'Choose a clear name for this chat.'
          : 'Leave the name blank to use Conversation 1, 2, and so on.'
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor={inputId}>Name</Label>
          <Input
            id={inputId}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder={isRename ? 'Conversation name' : 'Optional name'}
            autoFocus
            disabled={isPending}
            maxLength={255}
          />
        </div>

        {localError || error ? (
          <p className="text-sm text-[var(--color-destructive)]" role="alert">
            {localError || error}
          </p>
        ) : null}

        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            disabled={isPending}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={isPending}>
            {isPending
              ? isRename
                ? 'Saving…'
                : 'Creating…'
              : isRename
                ? 'Save'
                : 'Create'}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
