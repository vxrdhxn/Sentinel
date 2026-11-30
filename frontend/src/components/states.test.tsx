import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { EmptyState } from './EmptyState.tsx'
import { ErrorState } from './ErrorState.tsx'
import { LoadingState } from './LoadingState.tsx'
import { PageHeader } from './PageHeader.tsx'

describe('PageHeader', () => {
  it('renders title, description and actions', () => {
    render(<PageHeader title="Targets" description="All targets" actions={<button>Add</button>} />)

    expect(screen.getByRole('heading', { level: 1, name: 'Targets' })).toBeInTheDocument()
    expect(screen.getByText('All targets')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Add' })).toBeInTheDocument()
  })
})

describe('LoadingState', () => {
  it('announces loading with a default label', () => {
    render(<LoadingState />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading…')
  })

  it('accepts a custom label', () => {
    render(<LoadingState label="Loading findings…" />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading findings…')
  })
})

describe('EmptyState', () => {
  it('renders title, description and action', () => {
    render(<EmptyState title="Nothing here" description="Add one" action={<a href="/x">New</a>} />)

    expect(screen.getByRole('heading', { name: 'Nothing here' })).toBeInTheDocument()
    expect(screen.getByText('Add one')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'New' })).toBeInTheDocument()
  })
})

describe('ErrorState', () => {
  it('renders an alert with defaults and no retry button', () => {
    render(<ErrorState />)

    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('calls onRetry when retrying', async () => {
    const onRetry = vi.fn()
    render(<ErrorState message="Scan failed" onRetry={onRetry} />)

    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(screen.getByRole('alert')).toHaveTextContent('Scan failed')
    expect(onRetry).toHaveBeenCalledOnce()
  })
})
