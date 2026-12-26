import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { db } from '../mocks/data.ts'
import { queryKeys, useRefreshAfterScan } from './queries.ts'
import type { ScanStatus } from './types.ts'

function setup(status: ScanStatus['status']) {
  const seed = db.scans[0]
  if (seed === undefined) throw new Error('missing seed scan')
  const client = new QueryClient()
  const invalidate = vi.spyOn(client, 'invalidateQueries')
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  const hook = renderHook(
    (current: ScanStatus['status']) => {
      useRefreshAfterScan({ ...seed, status: current })
    },
    { wrapper, initialProps: status },
  )
  return { ...hook, invalidate }
}

describe('useRefreshAfterScan', () => {
  it('refreshes findings once, when a watched scan finishes', () => {
    const { rerender, invalidate } = setup('running')
    expect(invalidate).not.toHaveBeenCalled()

    rerender('completed')
    rerender('completed')

    const refreshed = invalidate.mock.calls.map(([filters]) => filters?.queryKey)
    expect(refreshed.filter((key) => key === queryKeys.findings.all)).toHaveLength(1)
  })

  it('refreshes nothing for a scan that had already finished', () => {
    const { rerender, invalidate } = setup('completed')
    rerender('completed')
    expect(invalidate).not.toHaveBeenCalled()
  })
})
