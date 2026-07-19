import { useParams } from 'react-router-dom'
import { PromptEditor } from '@/components/PromptEditor'

export function ProjectDetailPage() {
  const { projectId } = useParams()
  return <PromptEditor projectId={projectId} />
}
