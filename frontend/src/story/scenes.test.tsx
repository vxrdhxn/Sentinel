import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'

import { renderAt } from '../test/render.tsx'
import { CopiesScene } from './CopiesScene.tsx'
import { RiskScene } from './RiskScene.tsx'

it('scores the example as the backend does', async () => {
  const user = userEvent.setup()
  render(<RiskScene />)
  expect(screen.getByText('Risk 47 of 100')).toBeInTheDocument()
  expect(screen.getByText('Medium')).toBeInTheDocument()

  await user.click(screen.getByRole('radio', { name: 'Cloud credential' }))
  await user.click(screen.getByRole('radio', { name: 'Everyone' }))
  await user.click(screen.getByRole('radio', { name: 'Deployment or CI' }))
  expect(screen.getByText('Risk 90 of 100')).toBeInTheDocument()
  expect(screen.getByText('Critical')).toBeInTheDocument()
})

it('rotates every copy at once', async () => {
  render(<CopiesScene />)
  await userEvent.click(screen.getByRole('button', { name: 'Rotate it once' }))
  const copies = screen.getAllByText('plum-anchor-tide')
  expect(copies).toHaveLength(4)
  copies.forEach((copy) => {
    expect(copy).toHaveClass('line-through')
  })
})

it('sends focus from the end of the story to the sign-in form', async () => {
  const { user } = renderAt('/login', { as: null })
  await user.click(await screen.findByRole('button', { name: 'Go to sign in' }))
  expect(screen.getByLabelText('Email')).toHaveFocus()
})
