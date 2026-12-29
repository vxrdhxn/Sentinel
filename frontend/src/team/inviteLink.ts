/**
 * An invitation's link. The token is in the fragment, which browsers do not send, so it does not
 * end up in any server's access log.
 */
export function inviteLink(token: string): string {
  return `${window.location.origin}/join#${new URLSearchParams({ token }).toString()}`
}

/** The token from the fragment of an invitation's link, or an empty string. */
export function inviteToken(hash: string): string {
  return new URLSearchParams(hash.replace(/^#/, '')).get('token') ?? ''
}
