import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Trash2 } from 'lucide-react'
import { createProject, deleteProject, listProjects } from '@/api/projects'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

export function ProjectsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [formError, setFormError] = useState('')
  const [actionError, setActionError] = useState('')

  const { data: projects = [], isLoading, isError, error } = useQuery({
    queryKey: ['projects'],
    queryFn: listProjects,
  })

  const createMutation = useMutation({
    mutationFn: createProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setShowForm(false)
      setFormError('')
    },
    onError: (err) => setFormError(getErrorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setActionError('')
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  function handleCreate(event) {
    event.preventDefault()
    setFormError('')
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name') || '').trim()
    const description = String(form.get('description') || '').trim() || null
    createMutation.mutate({ name, description })
  }

  function handleEdit(event, projectId) {
    event.preventDefault()
    event.stopPropagation()
    navigate(`/projects/${projectId}`, { state: { openEdit: true } })
  }

  function handleDelete(event, project) {
    event.preventDefault()
    event.stopPropagation()
    if (!window.confirm(`Delete “${project.name}”? This cannot be undone.`)) return
    setActionError('')
    deleteMutation.mutate(project.id)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Projects</h1>
          <p className="mt-1 text-[var(--color-muted-foreground)]">
            Create and manage your chatbot projects
          </p>
        </div>
        <Button type="button" onClick={() => setShowForm((v) => !v)}>
          {showForm ? 'Cancel' : 'New project'}
        </Button>
      </div>

      {showForm ? (
        <form
          onSubmit={handleCreate}
          className="space-y-4 rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-5"
        >
          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input id="name" name="name" required placeholder="Support bot" autoFocus />
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Input id="description" name="description" placeholder="Optional" />
          </div>
          {formError ? (
            <p className="text-sm text-[var(--color-destructive)]" role="alert">
              {formError}
            </p>
          ) : null}
          <Button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? 'Creating…' : 'Create project'}
          </Button>
        </form>
      ) : null}

      {isLoading ? (
        <p className="text-sm text-[var(--color-muted-foreground)]">Loading projects…</p>
      ) : null}

      {isError ? (
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {getErrorMessage(error)}
        </p>
      ) : null}

      {actionError ? (
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {actionError}
        </p>
      ) : null}

      {!isLoading && !isError && projects.length === 0 ? (
        <p className="text-sm text-[var(--color-muted-foreground)]">
          No projects yet. Create one to get started.
        </p>
      ) : null}

      <ul className="space-y-3">
        {projects.map((project) => (
          <li key={project.id}>
            <div className="flex items-center gap-3 rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-4 transition-colors hover:border-[var(--color-primary)]">
              <Link to={`/projects/${project.id}`} className="min-w-0 flex-1">
                <h2 className="font-medium">{project.name}</h2>
                {project.description ? (
                  <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
                    {project.description}
                  </p>
                ) : (
                  <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">No description</p>
                )}
              </Link>
              <div className="flex shrink-0 items-center gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label={`Edit ${project.name}`}
                  title="Edit"
                  className="h-9 w-9 p-0"
                  onClick={(event) => handleEdit(event, project.id)}
                >
                  <Pencil className="h-4 w-4" />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label={`Delete ${project.name}`}
                  title="Delete"
                  className="h-9 w-9 p-0 text-[var(--color-destructive)]"
                  disabled={deleteMutation.isPending}
                  onClick={(event) => handleDelete(event, project)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
