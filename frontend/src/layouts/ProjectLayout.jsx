import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deleteProject, getProject, updateProject } from '@/api/projects'
import { ConversationSidebar } from '@/components/ConversationSidebar'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ProjectLayout() {
  const { projectId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [formError, setFormError] = useState('')
  const [editing, setEditing] = useState(Boolean(location.state?.openEdit))

  const {
    data: project,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['projects', projectId],
    queryFn: () => getProject(projectId),
    enabled: Boolean(projectId),
  })

  useEffect(() => {
    if (project) {
      setName(project.name ?? '')
      setDescription(project.description ?? '')
    }
  }, [project])

  useEffect(() => {
    if (location.state?.openEdit) {
      setEditing(true)
      navigate(location.pathname, { replace: true, state: {} })
    }
  }, [location.pathname, location.state, navigate])

  const updateMutation = useMutation({
    mutationFn: (payload) => updateProject(projectId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['projects', projectId], updated)
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setEditing(false)
      setFormError('')
    },
    onError: (err) => setFormError(getErrorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: () => deleteProject(projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      navigate('/', { replace: true })
    },
    onError: (err) => setFormError(getErrorMessage(err)),
  })

  function handleSave(event) {
    event.preventDefault()
    setFormError('')
    updateMutation.mutate({
      name: name.trim(),
      description: description.trim() || null,
    })
  }

  function handleDelete() {
    if (!window.confirm('Delete this project? This cannot be undone.')) return
    setFormError('')
    deleteMutation.mutate()
  }

  if (isLoading) {
    return <p className="text-sm text-[var(--color-muted-foreground)]">Loading project…</p>
  }

  if (isError) {
    return (
      <div className="space-y-4">
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {getErrorMessage(error)}
        </p>
        <Link
          to="/"
          className="inline-flex h-10 items-center rounded-md border border-[var(--color-border)] px-4 text-sm hover:bg-[var(--color-muted)]"
        >
          Back to projects
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/"
          className="text-sm text-[var(--color-muted-foreground)] hover:text-[var(--color-foreground)]"
        >
          ← Projects
        </Link>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">{project.name}</h1>
        <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
          {project.description || 'No description'}
        </p>
      </div>

      {editing ? (
        <form
          onSubmit={handleSave}
          className="space-y-4 rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-5"
        >
          <div className="space-y-2">
            <Label htmlFor="edit-name">Name</Label>
            <Input
              id="edit-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="edit-description">Description</Label>
            <Input
              id="edit-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional"
            />
          </div>
          {formError ? (
            <p className="text-sm text-[var(--color-destructive)]" role="alert">
              {formError}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={updateMutation.isPending}>
              {updateMutation.isPending ? 'Saving…' : 'Save changes'}
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => setEditing(false)}
              disabled={updateMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={handleDelete}
              disabled={deleteMutation.isPending}
              className="border-[var(--color-destructive)] text-[var(--color-destructive)]"
            >
              {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
            </Button>
          </div>
        </form>
      ) : null}

      {!editing && formError ? (
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {formError}
        </p>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[16rem_minmax(0,1fr)] lg:h-[calc(100vh-14rem)] lg:min-h-[28rem]">
        <div className="min-h-[20rem] lg:min-h-0 lg:h-full">
          <ConversationSidebar projectId={projectId} />
        </div>
        <div className="min-h-[28rem] min-w-0 lg:min-h-0 lg:h-full">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
