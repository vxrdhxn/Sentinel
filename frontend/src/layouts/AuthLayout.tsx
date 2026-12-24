import { Outlet } from 'react-router'

/** Minimal layout for unauthenticated pages such as login. */
export function AuthLayout() {
  return (
    <main className="page-area flex min-h-screen items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-sm">
        <Outlet />
      </div>
    </main>
  )
}
