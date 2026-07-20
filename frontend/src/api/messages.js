import api from './client'

export async function listMessages(conversationId, { cursor, limit = 50 } = {}) {
  const { data } = await api.get(`/conversations/${conversationId}/messages`, {
    params: {
      ...(cursor ? { cursor } : {}),
      limit,
    },
  })
  return data
}
