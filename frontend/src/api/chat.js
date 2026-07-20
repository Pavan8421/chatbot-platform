import api from './client'

export async function sendChat(conversationId, { content, model, fileIds = [] }) {
  const { data } = await api.post(`/conversations/${conversationId}/chat`, {
    content,
    ...(model ? { model } : {}),
    ...(fileIds.length ? { file_ids: fileIds } : {}),
  })
  return data
}
