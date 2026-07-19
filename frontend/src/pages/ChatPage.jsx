import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getConversation } from '@/api/conversations'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ChatPage() {
  const { conversationId } = useParams()

  const {
    data: conversation,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['conversations', conversationId],
    queryFn: () => getConversation(conversationId),
    enabled: Boolean(conversationId),
  })

  if (isLoading) {
    return (
      <p className="text-sm text-[var(--color-muted-foreground)]">Loading conversation…</p>
    )
  }

  if (isError) {
    return (
      <p className="text-sm text-[var(--color-destructive)]" role="alert">
        {getErrorMessage(error)}
      </p>
    )
  }

  return (
    <div className="flex min-h-[28rem] flex-col rounded-lg border border-[var(--color-border)] bg-[var(--color-card)]">
      <div className="border-b border-[var(--color-border)] px-5 py-4">
        <h2 className="text-lg font-semibold tracking-tight">{conversation.title}</h2>
        <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
          Chat shell — messages arrive in the next phase
        </p>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-2 px-5 py-12 text-center">
        <p className="text-sm text-[var(--color-muted-foreground)]">
          No messages yet. Sending will be available once chat is wired up.
        </p>
      </div>
    </div>
  )
}
