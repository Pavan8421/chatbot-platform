import { useParams } from 'react-router-dom'
import { ProjectFilesPanel } from '@/components/ProjectFilesPanel'
import { PromptEditor } from '@/components/PromptEditor'

export function ProjectDetailPage() {
  const { projectId } = useParams()

  return (
    <div className="h-full min-h-0 max-h-[70vh] overflow-y-auto overscroll-contain lg:max-h-none">
      <div className="space-y-6">
        <PromptEditor projectId={projectId} />
        <ProjectFilesPanel projectId={projectId} />
      </div>
    </div>
  )
}
