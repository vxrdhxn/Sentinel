import type { Webhook, WebhookEvent } from '../api/types.ts'

export const EVENTS: { value: WebhookEvent; label: string }[] = [
  { value: 'scan.completed', label: 'A scan completes' },
  { value: 'scan.failed', label: 'A scan fails' },
]

export function eventLabels(events: WebhookEvent[]): string[] {
  return EVENTS.filter((event) => events.includes(event.value)).map((event) => event.label)
}

/** The host, which says who receives the results, apart from the rest of the address. */
export function splitUrl(url: string): { host: string; path: string } {
  try {
    const { host, pathname, search } = new URL(url)
    return { host, path: `${pathname}${search}` }
  } catch {
    return { host: url, path: '' }
  }
}

export interface Delivery {
  state: 'none' | 'arrived' | 'failed'
  label: string
  /** The receiver's answer, or why there was none. */
  detail: string | null
}

/** How the last delivery went, tests included. */
export function lastDelivery(
  webhook: Pick<Webhook, 'last_delivery_at' | 'last_status_code' | 'last_error'>,
): Delivery {
  if (webhook.last_delivery_at === null) {
    return { state: 'none', label: 'Nothing sent yet', detail: null }
  }
  if (webhook.last_error !== null) {
    const reason = webhook.last_error
    return {
      state: 'failed',
      label: 'Failed',
      detail: reason.charAt(0).toUpperCase() + reason.slice(1),
    }
  }
  return {
    state: 'arrived',
    label: 'Delivered',
    detail: webhook.last_status_code === null ? null : `HTTP ${String(webhook.last_status_code)}`,
  }
}
