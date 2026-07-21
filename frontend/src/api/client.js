import axios from 'axios'
import { useAuthStore } from '@/store/authStore'

function positiveTimeout(value, fallback) {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback
}

export const API_TIMEOUT_MS = positiveTimeout(import.meta.env.VITE_API_TIMEOUT_MS, 15000)
export const LONG_API_TIMEOUT_MS = positiveTimeout(
  import.meta.env.VITE_LONG_API_TIMEOUT_MS,
  75000,
)
export const UPLOAD_API_TIMEOUT_MS = positiveTimeout(
  import.meta.env.VITE_UPLOAD_API_TIMEOUT_MS,
  180000,
)

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: API_TIMEOUT_MS,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshPromise = null

function isAuthRetrySkipped(config) {
  const url = config?.url ?? ''
  return (
    url.includes('/auth/login') ||
    url.includes('/auth/register') ||
    url.includes('/auth/refresh') ||
    url.includes('/auth/logout')
  )
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config

    if (
      !original ||
      error.response?.status !== 401 ||
      original._retry ||
      isAuthRetrySkipped(original)
    ) {
      return Promise.reject(error)
    }

    original._retry = true

    try {
      if (!refreshPromise) {
        refreshPromise = api
          .post('/auth/refresh')
          .then((res) => {
            const { access_token, user } = res.data
            useAuthStore.getState().setSession({
              accessToken: access_token,
              user,
            })
            return access_token
          })
          .finally(() => {
            refreshPromise = null
          })
      }

      const accessToken = await refreshPromise
      original.headers = original.headers ?? {}
      original.headers.Authorization = `Bearer ${accessToken}`
      return api(original)
    } catch (refreshError) {
      useAuthStore.getState().clearAuth()
      return Promise.reject(refreshError)
    }
  },
)

export default api
