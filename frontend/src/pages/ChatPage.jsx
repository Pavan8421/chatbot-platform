import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { Pencil } from 'lucide-react'
import { getConversation, updateConversation } from '@/api/conversations'
import { ChatComposer } from '@/components/ChatComposer'
import { ConversationNameDialog } from '@/components/ConversationNameDialog'
import { MessageList } from '@/components/MessageList'
import { Button } from '@/components/ui/button'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ChatPage() {
  const { projectId, conversationId } = useParams()
  const queryClient = useQueryClient()
  const [isSending, setIsSending] = useState(false)
  const [renameOpen, setRenameOpen] = useState(false)
  const [renameError, setRenameError] = useState('')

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

  const renameMutation = useMutation({
    mutationFn: (title) => updateConversation(conversationId, { title }),
    onSuccess: (updated) => {
      queryClient.setQueryData(['conversations', conversationId], updated)
      queryClient.invalidateQueries({
        queryKey: ['projects', projectId, 'conversations'],
      })
      setRenameError('')
      setRenameOpen(false)
    },
    onError: (err) => setRenameError(getErrorMessage(err)),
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
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold tracking-tight">{conversation.title}</h2>
            <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
              Chat with your project assistant
            </p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="h-8 w-8 shrink-0 p-0"
            aria-label="Rename conversation"
            title="Rename"
            disabled={renameMutation.isPending}
            onClick={() => {
              setRenameError('')
              setRenameOpen(true)
            }}
          >
            <Pencil className="h-4 w-4" />
          </Button>
        </div>
      </div>
      <MessageList conversationId={conversationId} isSending={isSending} />
      <div className="shrink-0">
        <ChatComposer
          conversationId={conversationId}
          projectId={projectId}
          onPendingChange={setIsSending}
        />
      </div>

      <ConversationNameDialog
        open={renameOpen}
        mode="rename"
        initialTitle={conversation.title}
        isPending={renameMutation.isPending}
        error={renameError}
        onClose={() => {
          if (!renameMutation.isPending) {
            setRenameOpen(false)
            setRenameError('')
          }
        }}
        onSubmit={(title) => renameMutation.mutate(title)}
      />
    </div>
  )
}
