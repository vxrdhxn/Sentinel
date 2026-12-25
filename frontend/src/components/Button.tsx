import type { ComponentProps } from 'react'

import { buttonClass, dangerButtonClass, primaryButtonClass } from './styles.ts'

const VARIANT_CLASSES = {
  secondary: buttonClass,
  primary: primaryButtonClass,
  danger: dangerButtonClass,
} as const

interface ButtonProps extends ComponentProps<'button'> {
  variant?: keyof typeof VARIANT_CLASSES
  /** Shows the lamp passing along the lower edge, and blocks further clicks. */
  loading?: boolean
}

export function Button({
  variant = 'secondary',
  loading = false,
  type = 'button',
  disabled = false,
  className = '',
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading}
      className={`relative ${VARIANT_CLASSES[variant]} ${className}`}
      {...props}
    >
      {children}
      {loading && (
        <span aria-hidden="true" className="lamp-track absolute inset-x-0 bottom-0 h-0.5" />
      )}
    </button>
  )
}
