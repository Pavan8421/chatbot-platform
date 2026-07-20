import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getConversation } from '@/api/conversations'
import { ChatComposer } from '@/components/ChatComposer'
import { MessageList } from '@/components/MessageList'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ChatPage() {
  const { projectId, conversationId } = useParams()
  const [isSending, setIsSending] = useState(false)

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
    <div className="flex h-full max-h-[70vh] min-h-[28rem] flex-col overflow-hidden rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] lg:max-h-none">
      <div className="shrink-0 border-b border-[var(--color-border)] px-5 py-4">
        <h2 className="text-lg font-semibold tracking-tight">{conversation.title}</h2>
        <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
          Chat with your project assistant
        </p>
      </div>
      <MessageList conversationId={conversationId} isSending={isSending} />
      <div className="shrink-0">
        <ChatComposer
          conversationId={conversationId}
          projectId={projectId}
          onPendingChange={setIsSending}
        />
      </div>
    </div>
  )
}
