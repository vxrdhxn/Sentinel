import { act, fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { renderAt } from '../test/render.tsx'
import { niceMax } from './trends.ts'

async function findTrends() {
  return within(await screen.findByRole('region', { name: 'Trends' }))
}

describe('niceMax', () => {
  it('rounds up to 1, 2 or 5 times a power of ten', () => {
    expect([0, 1, 2, 3, 7, 10, 11, 42, 180, 999].map(niceMax)).toEqual([
      1, 1, 2, 5, 10, 10, 20, 50, 200, 1000,
    ])
  })
})

describe('TrendCharts', () => {
  it('shows 30 days by default, with both charts and a legend', async () => {
    renderAt('/')
    const trends = await findTrends()

    expect(await trends.findByRole('img', { name: /^Open findings per day/ })).toBeInTheDocument()
    expect(
      trends.getByRole('img', { name: /^Findings opened and resolved per day/ }),
    ).toBeInTheDocument()
    expect(trends.getByRole('button', { name: '30 days' })).toHaveAttribute('aria-pressed', 'true')
    // Legend entries, plus the matching table column headers.
    expect(trends.getAllByText('Opened')).toHaveLength(2)
    expect(trends.getAllByText('Resolved')).toHaveLength(2)

    const table = trends.getByRole('table', { name: 'Findings per day', hidden: true })
    expect(within(table).getAllByRole('row', { hidden: true })).toHaveLength(31)
  })

  it('switches the time range', async () => {
    const { user } = renderAt('/')
    const trends = await findTrends()
    await trends.findByRole('table', { name: 'Findings per day', hidden: true })

    await user.click(trends.getByRole('button', { name: '7 days' }))

    expect(trends.getByRole('button', { name: '7 days' })).toHaveAttribute('aria-pressed', 'true')
    const table = trends.getByRole('table', { name: 'Findings per day', hidden: true })
    await expect.poll(() => within(table).getAllByRole('row', { hidden: true }).length).toBe(8)
  })

  it('counts a finding opened today as opened and open', async () => {
    const seed = db.findings[0]
    if (seed === undefined) throw new Error('mock data has no findings')
    db.findings = [{ ...seed, status: 'discovered', created_at: new Date().toISOString() }]
    db.events = []
    renderAt('/')
    const trends = await findTrends()
    const table = await trends.findByRole('table', { name: 'Findings per day', hidden: true })

    // Newest day first: today, then yesterday.
    const [, today, yesterday] = within(table).getAllByRole('row', { hidden: true })
    const cells = (row: HTMLElement | undefined) => {
      if (row === undefined) throw new Error('missing row')
      return within(row)
        .getAllByRole('cell', { hidden: true })
        .map((cell) => Number(cell.textContent))
    }
    // Columns: open, opened, resolved, reopened.
    expect(cells(today)).toEqual([1, 1, 0, 0])
    expect(cells(yesterday)).toEqual([0, 0, 0, 0])
  })

  it('shows every series for the hovered day', async () => {
    renderAt('/')
    const trends = await findTrends()
    const chart = await trends.findByRole('img', { name: /^Open findings per day/ })

    fireEvent.pointerMove(chart, { clientX: 0 })

    const tooltip = within(await trends.findByRole('tooltip'))
    for (const label of ['Open', 'Opened', 'Resolved', 'Reopened']) {
      expect(tooltip.getByText(label)).toBeInTheDocument()
    }

    fireEvent.pointerLeave(chart)
    expect(trends.queryByRole('tooltip')).not.toBeInTheDocument()
  })
  it('reads the days with the arrow keys', async () => {
    const { user } = renderAt('/')
    const trends = await findTrends()
    const reader = await trends.findByRole('slider', { name: /Open findings per day/ })
    expect(trends.queryByRole('tooltip')).not.toBeInTheDocument()

    act(() => {
      reader.focus()
    })
    expect(trends.getByRole('tooltip')).toBeInTheDocument()
    expect(reader).toHaveAttribute('aria-valuetext', expect.stringMatching(/Open \d+, Opened \d+/))

    // jsdom does not move a range input with the keyboard, so change it directly.
    fireEvent.change(reader, { target: { value: '0' } })
    expect(reader).toHaveValue('0')

    await user.tab()
    await user.tab()
    await user.tab()
    expect(trends.queryByRole('tooltip')).not.toBeInTheDocument()
  })
})
