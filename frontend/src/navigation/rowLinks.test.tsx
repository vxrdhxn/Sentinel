import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { renderAt } from '../test/render.tsx'

it.each([
  ['/findings', 'Findings'],
  ['/scans', 'Scan history'],
])('going back from a row opened on %s returns to the list', async (path, table) => {
  const { user, router } = renderAt(path)
  await screen.findByRole('table', { name: table })
  const [link] = screen.getAllByRole('link', { name: /config\/settings|payments-service/ })
  if (!link) throw new Error('No row link found')

  await user.click(link)
  expect(router.state.location.pathname).toMatch(new RegExp(`^${path}/`))

  await router.navigate(-1)
  expect(router.state.location.pathname).toBe(path)
})
