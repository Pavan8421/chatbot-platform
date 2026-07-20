import api from './client'

export async function listProjectFiles(projectId) {
  const { data } = await api.get(`/projects/${projectId}/files`)
  return data
}

export async function uploadProjectFile(projectId, file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post(`/projects/${projectId}/files`, formData, {
    headers: {
      'Content-Type': undefined,
    },
  })
  return data
}

export async function deleteProjectFile(projectId, fileId) {
  await api.delete(`/projects/${projectId}/files/${fileId}`)
}

export async function listConversationFiles(conversationId) {
  const { data } = await api.get(`/conversations/${conversationId}/files`)
  return data
}

export async function uploadConversationFile(conversationId, file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post(`/conversations/${conversationId}/files`, formData, {
    headers: {
      'Content-Type': undefined,
    },
  })
  return data
}

export async function deleteConversationFile(conversationId, fileId) {
  await api.delete(`/conversations/${conversationId}/files/${fileId}`)
}
