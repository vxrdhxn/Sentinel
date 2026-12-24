import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'

import { SecondPass } from './SecondPass.tsx'

/** Reduced motion: the lamp jumps, so the whole story can be told with the keyboard. */
beforeEach(() => {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: query.includes('reduced-motion'),
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }))
  return () => {
    vi.unstubAllGlobals()
  }
})

it('finds, rotates and proves every credential with the keyboard', async () => {
  const user = userEvent.setup()
  render(<SecondPass />)
  const lamp = screen.getByRole('slider', { name: 'Inspection lamp' })
  const notes = screen.getByRole('list', { name: 'Found by the lamp' })

  expect(lamp).toHaveAttribute('aria-valuetext', 'Line 6 of 14, exposed credential')
  expect(within(notes).getAllByRole('listitem')).toHaveLength(1)

  lamp.focus()
  await user.keyboard('{End}')
  expect(screen.getByRole('status')).toHaveTextContent('3 credentials, in plain sight.')

  await user.click(screen.getByRole('button', { name: 'Rotate Cloud credential' }))
  expect(screen.getByRole('status')).toHaveTextContent('Rotated. Not proven.')
  await user.click(screen.getByRole('button', { name: 'Run the second pass' }))
  expect(screen.getByRole('status')).toHaveTextContent('2 still glow.')

  await user.click(screen.getByRole('button', { name: 'Rotate Database credential' }))
  await user.click(screen.getByRole('button', { name: 'Rotate Credential' }))
  lamp.focus()
  await user.keyboard('{End}')
  expect(screen.getByRole('status')).toHaveTextContent('Nothing glows.')
  expect(within(notes).getAllByText('Proven gone')).toHaveLength(3)

  await user.click(screen.getByRole('button', { name: 'Start again' }))
  expect(within(notes).getAllByRole('listitem')).toHaveLength(1)
})

it('keeps focus on a rotate button after using it', async () => {
  const user = userEvent.setup()
  render(<SecondPass />)
  await user.click(screen.getByRole('button', { name: 'Rotate Database credential' }))
  expect(screen.getByRole('button', { name: 'Database credential rotated' })).toHaveFocus()
})
