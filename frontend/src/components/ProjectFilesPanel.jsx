import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Trash2, Upload } from 'lucide-react'
import {
  deleteProjectFile,
  listProjectFiles,
  uploadProjectFile,
} from '@/api/files'
import { Dialog } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join(', ')
  }
  return error?.message || 'Something went wrong'
}

function formatBytes(size) {
  const value = Number(size) || 0
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

export function ProjectFilesPanel({ projectId }) {
  const queryClient = useQueryClient()
  const inputRef = useRef(null)
  const [actionError, setActionError] = useState('')
  const [deleteTarget, setDeleteTarget] = useState(null)

  const {
    data,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['projects', projectId, 'files'],
    queryFn: () => listProjectFiles(projectId),
    enabled: Boolean(projectId),
  })

  const files = data?.items ?? []

  const uploadMutation = useMutation({
    mutationFn: (file) => uploadProjectFile(projectId, file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects', projectId, 'files'] })
      setActionError('')
      if (inputRef.current) inputRef.current.value = ''
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: (fileId) => deleteProjectFile(projectId, fileId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects', projectId, 'files'] })
      setActionError('')
      setDeleteTarget(null)
    },
    onError: (err) => setActionError(getErrorMessage(err)),
  })

  function handleFileChange(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setActionError('')
    uploadMutation.mutate(file)
  }

  return (
    <>
      <section className="space-y-4 rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">Project files</h2>
            <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
              Upload files for this project. They are sent to OpenAI and used as
              context in every chat under this project.
            </p>
          </div>
          <div>
            <input
              ref={inputRef}
              type="file"
              className="hidden"
              onChange={handleFileChange}
              disabled={uploadMutation.isPending}
            />
            <Button
              type="button"
              variant="outline"
              disabled={uploadMutation.isPending}
              onClick={() => inputRef.current?.click()}
            >
              <Upload className="h-4 w-4" />
              {uploadMutation.isPending ? 'Uploading…' : 'Upload file'}
            </Button>
          </div>
        </div>

        {isLoading ? (
          <p className="text-sm text-[var(--color-muted-foreground)]">Loading files…</p>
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

        {!isLoading && !isError && files.length === 0 ? (
          <p className="text-sm text-[var(--color-muted-foreground)]">
            No files yet. Upload a PDF or document to get started.
          </p>
        ) : null}

        {files.length > 0 ? (
          <ul className="divide-y divide-[var(--color-border)] rounded-md border border-[var(--color-border)]">
            {files.map((file) => (
              <li
                key={file.id}
                className="flex items-center gap-3 px-3 py-2.5"
              >
                <FileText className="h-4 w-4 shrink-0 text-[var(--color-muted-foreground)]" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{file.filename}</p>
                  <p className="text-xs text-[var(--color-muted-foreground)]">
                    {formatBytes(file.size)}
                    {file.mime_type ? ` · ${file.mime_type}` : ''}
                  </p>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-8 w-8 shrink-0 p-0 text-[var(--color-destructive)]"
                  aria-label={`Delete ${file.filename}`}
                  title="Delete"
                  disabled={deleteMutation.isPending}
                  onClick={() => setDeleteTarget(file)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </li>
            ))}
          </ul>
        ) : null}
      </section>

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => {
          if (!deleteMutation.isPending) setDeleteTarget(null)
        }}
        title="Delete file?"
        description={
          deleteTarget
            ? `“${deleteTarget.filename}” will be removed from this project and from OpenAI. This cannot be undone.`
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
