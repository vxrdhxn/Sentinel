/** Same rules as RegisterRequest in backend/app/api/v1/schemas/auth.py. */
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 128

/** Why a new password cannot be used, if it cannot. */
export function passwordProblem(password: string): string | undefined {
  if (password.length < PASSWORD_MIN_LENGTH)
    return `Use at least ${String(PASSWORD_MIN_LENGTH)} characters.`
  if (password.length > PASSWORD_MAX_LENGTH)
    return `Use at most ${String(PASSWORD_MAX_LENGTH)} characters.`
  return undefined
}
