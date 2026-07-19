import { useEffect } from 'react'
import { refresh } from '@/api/auth'
import { useAuthStore } from '@/store/authStore'

let sharedBootstrap = null

function ensureBootstrap() {
  if (!sharedBootstrap) {
    sharedBootstrap = refresh()
      .then((data) => ({ ok: true, data }))
      .catch(() => ({ ok: false }))
  }
  return sharedBootstrap
}

/**
 * On app load, try refresh cookie → restore access token + user.
 * Shared promise avoids React StrictMode double-refresh rotating the cookie twice.
 */
export function AuthBootstrap({ children }) {
  const authReady = useAuthStore((s) => s.authReady)
  const setSession = useAuthStore((s) => s.setSession)
  const clearAuth = useAuthStore((s) => s.clearAuth)
  const setAuthReady = useAuthStore((s) => s.setAuthReady)

  useEffect(() => {
    let cancelled = false

    ensureBootstrap().then((result) => {
      if (cancelled) return
      if (result.ok) {
        setSession({
          accessToken: result.data.access_token,
          user: result.data.user,
        })
      } else {
        clearAuth()
      }
      setAuthReady(true)
    })

    return () => {
      cancelled = true
    }
  }, [clearAuth, setAuthReady, setSession])

  if (!authReady) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--color-muted-foreground)]">
        Loading session…
      </div>
    )
  }

  return children
}
