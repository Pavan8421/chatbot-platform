import api from './client'

export async function getPrompt(projectId) {
  const { data } = await api.get(`/projects/${projectId}/prompt`)
  return data
}

export async function updatePrompt(projectId, payload) {
  const { data } = await api.put(`/projects/${projectId}/prompt`, payload)
  return data
}
