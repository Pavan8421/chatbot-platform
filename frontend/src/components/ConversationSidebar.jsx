import { useState } from 'react'
import { NavLink, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MessageSquare, Pencil, Plus, Trash2 } from 'lucide-react'
import {
  createConversation,
  deleteConversation,
  listConversations,
  updateConversation,
} from '@/api/conversations'
import { ConversationNameDialog } from '@/components/ConversationNameDialog'
import { Dialog } from '@/components/ui/dialog'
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
  const [createOpen, setCreateOpen] = useState(false)
  const [renameTarget, setRenameTarget] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [dialogError, setDialogError] = useState('')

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
    mutationFn: (payload) => createConversation(projectId, payload),
    onSuccess: (conversation) => {
      queryClient.invalidateQueries({
        queryKey: ['projects', projectId, 'conversations'],
      })
      setActionError('')
      setDialogError('')
      setCreateOpen(false)
      navigate(`/projects/${projectId}/chat/${conversation.id}`)
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const renameMutation = useMutation({
    mutationFn: ({ id, title }) => updateConversation(id, { title }),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({
        queryKey: ['projects', projectId, 'conversations'],
      })
      queryClient.setQueryData(['conversations', updated.id], updated)
      setActionError('')
      setDialogError('')
      setRenameTarget(null)
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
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
      setDeleteTarget(null)
      if (deletedId === activeConversationId) {
        navigate(`/projects/${projectId}`, { replace: true })
      }
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  function openCreate() {
    setDialogError('')
    setActionError('')
    setCreateOpen(true)
  }

  function openRename(event, conversation) {
    event.preventDefault()
    event.stopPropagation()
    setDialogError('')
    setActionError('')
    setRenameTarget(conversation)
  }

  function openDelete(event, conversation) {
    event.preventDefault()
    event.stopPropagation()
    setActionError('')
    setDeleteTarget(conversation)
  }

  function handleCreateSubmit(title) {
    createMutation.mutate(title ? { title } : {})
  }

  function handleRenameSubmit(title) {
    if (!renameTarget) return
    renameMutation.mutate({ id: renameTarget.id, title })
  }

  const busy =
    createMutation.isPending || renameMutation.isPending || deleteMutation.isPending

  return (
    <>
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
            disabled={busy}
            onClick={openCreate}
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
                    aria-label={`Rename ${conversation.title}`}
                    title="Rename"
                    className="h-8 w-8 shrink-0 p-0 opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
                    disabled={busy}
                    onClick={(event) => openRename(event, conversation)}
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label={`Delete ${conversation.title}`}
                    title="Delete"
                    className="h-8 w-8 shrink-0 p-0 opacity-0 text-[var(--color-destructive)] group-hover:opacity-100 focus-visible:opacity-100"
                    disabled={busy}
                    onClick={(event) => openDelete(event, conversation)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <ConversationNameDialog
        open={createOpen}
        mode="create"
        initialTitle=""
        isPending={createMutation.isPending}
        error={dialogError}
        onClose={() => {
          if (!createMutation.isPending) {
            setCreateOpen(false)
            setDialogError('')
          }
        }}
        onSubmit={handleCreateSubmit}
      />

      <ConversationNameDialog
        open={Boolean(renameTarget)}
        mode="rename"
        initialTitle={renameTarget?.title ?? ''}
        isPending={renameMutation.isPending}
        error={dialogError}
        onClose={() => {
          if (!renameMutation.isPending) {
            setRenameTarget(null)
            setDialogError('')
          }
        }}
        onSubmit={handleRenameSubmit}
      />

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => {
          if (!deleteMutation.isPending) setDeleteTarget(null)
        }}
        title="Delete conversation?"
        description={
          deleteTarget
            ? `“${deleteTarget.title}” will be permanently deleted. This cannot be undone.`
            : undefined
        }
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={deleteMutation.isPending}
            onClick={() => setDeleteTarget(null)}
          >
            Cancel
          </Button>
          <Button
            type="button"
            disabled={deleteMutation.isPending}
            className="bg-[var(--color-destructive)] text-white hover:opacity-90"
            onClick={() => {
              if (!deleteTarget) return
              deleteMutation.mutate(deleteTarget.id)
            }}
          >
            {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
          </Button>
        </div>
      </Dialog>
    </>
  )
}
