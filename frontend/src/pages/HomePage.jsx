import { useQuery } from '@tanstack/react-query'
import { getHealth } from '@/api/health'

/**
 * Protected placeholder home — projects UI arrives in Phase 2.
 */
export function HomePage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    retry: false,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Projects</h1>
        <p className="mt-1 text-[var(--color-muted-foreground)]">
          Project list and CRUD land in Phase 2. This page confirms the app shell and API wiring.
        </p>
      </div>

      <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-card)] p-5">
        <h2 className="text-sm font-medium uppercase tracking-wide text-[var(--color-muted-foreground)]">
          API health
        </h2>
        {isLoading && <p className="mt-3 text-sm">Checking backend…</p>}
        {isError && (
          <p className="mt-3 text-sm text-[var(--color-destructive)]">
            Backend unreachable. Start the API and Docker (Postgres/Redis), then refresh.
          </p>
        )}
        {data && (
          <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-[var(--color-muted-foreground)]">Status</dt>
              <dd className="font-medium">{data.status}</dd>
            </div>
            <div>
              <dt className="text-[var(--color-muted-foreground)]">Database</dt>
              <dd className="font-medium">{data.database}</dd>
            </div>
            <div>
              <dt className="text-[var(--color-muted-foreground)]">Redis</dt>
              <dd className="font-medium">{data.redis}</dd>
            </div>
          </dl>
        )}
      </div>
    </div>
  )
}
