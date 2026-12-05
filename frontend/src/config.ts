const DEFAULT_API_BASE_URL = 'http://localhost:8000'

/**
 * Normalizes the configured API base URL, falling back to the local backend.
 *
 * `/` means same origin: requests go to `/api/...` on the host that served the page, as in
 * the frontend container, where nginx proxies `/api` to the backend.
 */
export function resolveApiBaseUrl(value: string | undefined): string {
  const trimmed = value?.trim() ?? ''
  // Blank values fall back too, so an empty VITE_API_BASE_URL behaves like an unset one.
  return (trimmed === '' ? DEFAULT_API_BASE_URL : trimmed).replace(/\/+$/, '')
}

export const config = {
  apiBaseUrl: resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL),
} as const
