import { config } from './config.ts'

function App() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="max-w-md text-center">
        <h1 className="text-4xl font-semibold tracking-tight">Sentinel</h1>
        <p className="mt-3 text-slate-600 dark:text-slate-400">
          Secret discovery, governance and lifecycle management.
        </p>
        <p className="mt-6 text-sm text-slate-500">
          API: <code className="font-mono">{config.apiBaseUrl}</code>
        </p>
      </div>
    </main>
  )
}

export default App
