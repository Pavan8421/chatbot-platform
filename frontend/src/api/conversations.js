import api from './client'

export async function listConversations(projectId) {
  const { data } = await api.get(`/projects/${projectId}/conversations`)
  return data
}

export async function createConversation(projectId, payload = {}) {
  const { data } = await api.post(`/projects/${projectId}/conversations`, payload)
  return data
}

export async function getConversation(conversationId) {
  const { data } = await api.get(`/conversations/${conversationId}`)
  return data
}

export async function updateConversation(conversationId, payload) {
  const { data } = await api.patch(`/conversations/${conversationId}`, payload)
  return data
}

export async function deleteConversation(conversationId) {
  await api.delete(`/conversations/${conversationId}`)
}
