import { Link, Outlet, useNavigate } from 'react-router-dom'
import { logout as logoutRequest } from '@/api/auth'
import { Button } from '@/components/ui/button'
import { useAuthStore } from '@/store/authStore'

export function AppLayout() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const clearAuth = useAuthStore((s) => s.clearAuth)

  async function handleSignOut() {
    try {
      await logoutRequest()
    } catch {
      // Still clear local session if API logout fails.
    } finally {
      clearAuth()
      navigate('/login', { replace: true })
    }
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-[var(--color-border)] bg-[var(--color-card)]/80 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4">
          <Link to="/" className="font-semibold tracking-tight">
            Chatbot Platform
          </Link>
          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-[var(--color-muted-foreground)] sm:inline">
              {user?.email ?? 'Signed in'}
            </span>
            <Button variant="outline" size="sm" onClick={handleSignOut}>
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
