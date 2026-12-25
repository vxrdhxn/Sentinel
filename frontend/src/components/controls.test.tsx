import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'

import { Button } from './Button.tsx'
import { SelectField, TextField } from './Field.tsx'

it('blocks clicks while loading and says it is busy', async () => {
  const onClick = vi.fn()
  render(
    <Button loading onClick={onClick}>
      Save
    </Button>,
  )
  const button = screen.getByRole('button', { name: 'Save' })
  await userEvent.click(button)
  expect(onClick).not.toHaveBeenCalled()
  expect(button).toBeDisabled()
  expect(button).toHaveAttribute('aria-busy', 'true')
})

it('does not submit a form unless asked to', () => {
  render(<Button>Cancel</Button>)
  expect(screen.getByRole('button', { name: 'Cancel' })).toHaveAttribute('type', 'button')
})

it('ties the error and the hint to the input', () => {
  render(<TextField label="Email" hint="Work address" error="Enter your email address." />)
  const input = screen.getByRole('textbox', { name: 'Email' })
  expect(input).toBeInvalid()
  expect(input).toHaveAccessibleDescription('Enter your email address. Work address')
})

it('labels a select', () => {
  render(
    <SelectField label="Severity">
      <option>All</option>
    </SelectField>,
  )
  const select = screen.getByRole('combobox', { name: 'Severity' })
  expect(select).toBeValid()
  expect(select).not.toHaveAttribute('aria-describedby')
})
