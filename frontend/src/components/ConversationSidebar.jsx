import { useState } from 'react'
import { NavLink, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MessageSquare, Plus, Trash2 } from 'lucide-react'
import {
  createConversation,
  deleteConversation,
  listConversations,
} from '@/api/conversations'
import { Button } from '@/components/ui/button'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ConversationSidebar({ projectId }) {
  const { conversationId: activeConversationId } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [actionError, setActionError] = useState('')

  const {
    data: conversations = [],
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['projects', projectId, 'conversations'],
    queryFn: () => listConversations(projectId),
    enabled: Boolean(projectId),
  })

  const createMutation = useMutation({
    mutationFn: () => createConversation(projectId, {}),
    onSuccess: (conversation) => {
      queryClient.invalidateQueries({
        queryKey: ['projects', projectId, 'conversations'],
      })
      setActionError('')
      navigate(`/projects/${projectId}/chat/${conversation.id}`)
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteConversation,
    onSuccess: (_data, deletedId) => {
      queryClient.invalidateQueries({
        queryKey: ['projects', projectId, 'conversations'],
      })
      queryClient.removeQueries({ queryKey: ['conversations', deletedId] })
      queryClient.removeQueries({ queryKey: ['conversations', deletedId, 'messages'] })
      setActionError('')
      if (deletedId === activeConversationId) {
        navigate(`/projects/${projectId}`, { replace: true })
      }
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  function handleDelete(event, conversation) {
    event.preventDefault()
    event.stopPropagation()
    if (!window.confirm(`Delete “${conversation.title}”? This cannot be undone.`)) {
      return
    }
    setActionError('')
    deleteMutation.mutate(conversation.id)
  }

  return (
    <aside className="flex h-full flex-col rounded-lg border border-[var(--color-border)] bg-[var(--color-card)]">
      <div className="flex items-center justify-between gap-2 border-b border-[var(--color-border)] p-3">
        <h2 className="text-sm font-semibold tracking-tight">Conversations</h2>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-8 w-8 p-0"
          aria-label="New conversation"
          title="New conversation"
          disabled={createMutation.isPending}
          onClick={() => createMutation.mutate()}
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {isLoading ? (
          <p className="px-2 py-3 text-sm text-[var(--color-muted-foreground)]">
            Loading…
          </p>
        ) : null}

        {isError ? (
          <p className="px-2 py-3 text-sm text-[var(--color-destructive)]" role="alert">
            {getErrorMessage(error)}
          </p>
        ) : null}

        {actionError ? (
          <p className="px-2 py-3 text-sm text-[var(--color-destructive)]" role="alert">
            {actionError}
          </p>
        ) : null}

        {!isLoading && !isError && conversations.length === 0 ? (
          <p className="px-2 py-3 text-sm text-[var(--color-muted-foreground)]">
            No conversations yet. Start one to chat.
          </p>
        ) : null}

        <ul className="space-y-1">
          {conversations.map((conversation) => (
            <li key={conversation.id}>
              <div className="group flex items-center gap-1 rounded-md hover:bg-[var(--color-muted)]">
                <NavLink
                  to={`/projects/${projectId}/chat/${conversation.id}`}
                  className={({ isActive }) =>
                    [
                      'flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-2 text-sm',
                      isActive
                        ? 'bg-[var(--color-muted)] font-medium text-[var(--color-foreground)]'
                        : 'text-[var(--color-muted-foreground)] hover:text-[var(--color-foreground)]',
                    ].join(' ')
                  }
                >
                  <MessageSquare className="h-4 w-4 shrink-0 opacity-70" />
                  <span className="truncate">{conversation.title}</span>
                </NavLink>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label={`Delete ${conversation.title}`}
                  title="Delete"
                  className="h-8 w-8 shrink-0 p-0 opacity-0 text-[var(--color-destructive)] group-hover:opacity-100 focus-visible:opacity-100"
                  disabled={deleteMutation.isPending}
                  onClick={(event) => handleDelete(event, conversation)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  )
}
