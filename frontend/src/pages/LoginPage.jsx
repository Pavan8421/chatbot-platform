import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuthStore } from '@/store/authStore'
import { useNavigate } from 'react-router-dom'

/**
 * Phase 0 shell — Phase 1 will call POST /auth/login.
 * Dev helper: "Continue as guest" sets a placeholder token so protected routes work.
 */
export function LoginPage() {
  const navigate = useNavigate()
  const setAccessToken = useAuthStore((s) => s.setAccessToken)
  const setUser = useAuthStore((s) => s.setUser)

  function handleSubmit(event) {
    event.preventDefault()
    // Wired in Phase 1
  }

  function continueAsGuest() {
    setAccessToken('dev-placeholder-token')
    setUser({ email: 'dev@example.com', name: 'Dev User' })
    navigate('/', { replace: true })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Sign in</h1>
        <p className="mt-1 text-sm text-[var(--color-muted-foreground)]">
          Use your email and password
        </p>
      </div>
      <form className="space-y-4" onSubmit={handleSubmit}>
        <div className="space-y-2">
          <Label htmlFor="email">Email</Label>
          <Input id="email" name="email" type="email" placeholder="you@example.com" autoComplete="email" />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input id="password" name="password" type="password" autoComplete="current-password" />
        </div>
        <Button type="submit" className="w-full" disabled>
          Sign in (Phase 1)
        </Button>
      </form>
      <Button type="button" variant="outline" className="w-full" onClick={continueAsGuest}>
        Continue as guest (dev)
      </Button>
      <p className="text-center text-sm text-[var(--color-muted-foreground)]">
        No account?{' '}
        <Link to="/register" className="font-medium text-[var(--color-primary)] hover:underline">
          Register
        </Link>
      </p>
    </div>
  )
}
