import { createElement, type ComponentType } from 'react'

/** The page's file could not be downloaded: no connection, or a newer version replaced it. */
export class PageLoadError extends Error {
  /** Downloads the file again. */
  readonly retry: () => Promise<void>

  constructor(retry: () => Promise<void>) {
    super('The page could not be downloaded')
    this.name = 'PageLoadError'
    this.retry = retry
  }
}

export interface LazyPage {
  /** Downloads the page once; after a failure, the next call tries again. */
  load: () => Promise<void>
  /** The parts of a route that show the page. */
  route: { Component: ComponentType; lazy: () => Promise<object> }
}

/**
 * A page in a file of its own. React Router remembers a failed download forever, so `lazy`
 * only ever waits, and the component reports the failure in a way that can be retried.
 */
export function lazyPage(importPage: () => Promise<ComponentType>): LazyPage {
  let page: ComponentType | null = null
  let pending: Promise<void> | null = null

  function load(): Promise<void> {
    if (page !== null) return Promise.resolve()
    pending ??= importPage()
      .then((component) => {
        page = component
      })
      .finally(() => {
        pending = null
      })
    return pending
  }

  function Component() {
    if (page === null) throw new PageLoadError(load)
    return createElement(page)
  }

  async function lazy() {
    await load().catch(() => undefined)
    return {}
  }

  return { load, route: { Component, lazy } }
}
