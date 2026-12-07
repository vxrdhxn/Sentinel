import { screen, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

// jsdom cannot download files: capture what the page hands to the browser instead.
let saved: { blob: Blob; filename: string }[] = []
const descriptors = {
  create: Object.getOwnPropertyDescriptor(URL, 'createObjectURL'),
  revoke: Object.getOwnPropertyDescriptor(URL, 'revokeObjectURL'),
}

function restore(name: 'createObjectURL' | 'revokeObjectURL', descriptor?: PropertyDescriptor) {
  if (descriptor === undefined) Reflect.deleteProperty(URL, name)
  else Object.defineProperty(URL, name, descriptor)
}

beforeEach(() => {
  saved = []
  let lastBlob: Blob | null = null
  URL.createObjectURL = (blob: Blob | MediaSource) => {
    lastBlob = blob as Blob
    return 'blob:mock'
  }
  URL.revokeObjectURL = () => undefined
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    if (lastBlob !== null) saved.push({ blob: lastBlob, filename: this.download })
  })
})

afterEach(() => {
  restore('createObjectURL', descriptors.create)
  restore('revokeObjectURL', descriptors.revoke)
  vi.restoreAllMocks()
})

describe('Findings CSV export', () => {
  it('downloads every finding as CSV', async () => {
    const { user } = renderAt('/findings')

    await user.click(await screen.findByRole('button', { name: 'Export CSV' }))

    expect(
      await screen.findByText(`Exported ${String(db.findings.length)} findings.`),
    ).toBeVisible()
    expect(saved).toHaveLength(1)
    expect(saved[0]?.filename).toBe('sentinel-findings-20261207.csv')
    const text = (await saved[0]?.blob.text()) ?? ''
    expect(text.split('\r\n')[0]).toBe('id,severity,status,repository,file_path,owner')
    expect(text.trim().split('\r\n')).toHaveLength(db.findings.length + 1)
  })

  it('exports only the filtered findings', async () => {
    const critical = db.findings.filter((finding) => finding.severity === 'critical').length
    const { user } = renderAt('/findings?severity=critical')

    await user.click(await screen.findByRole('button', { name: 'Export CSV' }))

    await waitFor(() => {
      expect(saved).toHaveLength(1)
    })
    const rows = ((await saved[0]?.blob.text()) ?? '').trim().split('\r\n').slice(1)
    expect(critical).toBeGreaterThan(0)
    expect(rows).toHaveLength(critical)
    expect(rows.every((row) => row.split(',')[1] === 'critical')).toBe(true)
  })

  it('says when the export was cut at the row limit', async () => {
    server.use(
      http.get(
        '*/api/v1/findings/export',
        () =>
          new HttpResponse('id\r\n', {
            headers: { 'X-Total-Count': '100000', 'X-Truncated': 'true' },
          }),
      ),
    )
    const { user } = renderAt('/findings')

    await user.click(await screen.findByRole('button', { name: 'Export CSV' }))

    expect(
      await screen.findByText(
        'Exported the newest 100000 findings; narrow the filters for the rest.',
      ),
    ).toBeVisible()
  })

  it('shows an error and saves nothing when the export fails', async () => {
    server.use(http.get('*/api/v1/findings/export', () => HttpResponse.json({}, { status: 503 })))
    const { user } = renderAt('/findings')

    await user.click(await screen.findByRole('button', { name: 'Export CSV' }))

    expect(
      await screen.findByText('The server is temporarily unavailable. Please try again.'),
    ).toBeVisible()
    expect(saved).toHaveLength(0)
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeEnabled()
  })
})
