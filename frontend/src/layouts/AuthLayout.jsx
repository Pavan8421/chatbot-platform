import { Link, Outlet } from 'react-router-dom'

export function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="mb-8 text-center">
        <Link to="/login" className="text-2xl font-semibold tracking-tight text-[var(--color-foreground)]">
          Chatbot Platform
        </Link>
        <p className="mt-2 text-sm text-[var(--color-muted-foreground)]">
          Sign in to manage projects and chat with your agents
        </p>
      </div>
      <div className="w-full max-w-md rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-6 shadow-sm">
        <Outlet />
      </div>
    </div>
  )
}
