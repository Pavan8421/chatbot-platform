import api, { LONG_API_TIMEOUT_MS } from './client'

export async function sendChat(conversationId, { content, model, fileIds = [] }) {
  const { data } = await api.post(
    `/conversations/${conversationId}/chat`,
    {
      content,
      ...(model ? { model } : {}),
      ...(fileIds.length ? { file_ids: fileIds } : {}),
    },
    { timeout: LONG_API_TIMEOUT_MS },
  )
  return data
}
