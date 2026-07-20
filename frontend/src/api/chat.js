import api from './client'

export async function sendChat(conversationId, { content, model }) {
  const { data } = await api.post(`/conversations/${conversationId}/chat`, {
    content,
    ...(model ? { model } : {}),
  })
  return data
}
