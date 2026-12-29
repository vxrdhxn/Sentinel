/**
 * Mock authentication mirroring the backend (backend/app/auth): bearer tokens, users with
 * roles in a workspace, and the permissions from backend/app/auth/roles.py.
 *
 * Unlike the backend, the mocks keep one set of targets, scans and findings, which every
 * account sees. That workspaces are kept apart is tested in tests/workspaces.
 *
 * Demo accounts for `npm run dev:mock` (fake credentials, mock mode only):
 *   admin@sentinel.dev / sentinel-admin          team account, the team's owner
 *   analyst@sentinel.dev / sentinel-analyst      team account
 *   viewer@sentinel.dev / sentinel-viewer        team account
 *   personal@sentinel.dev / sentinel-personal    personal account
 */
import type { AccountType, Invite, InviteCreated, Role, User } from '../api/types.ts'

export type AccountName = Role | 'personal'
export type Permission =
  | 'read'
  | 'scans:start'
  | 'findings:triage'
  | 'targets:manage'
  | 'rules:manage'
  | 'users:manage'
  | 'webhooks:manage'
  | 'settings:read'
  | 'server:use'
  | 'governance:manage'

const ROLE_PERMISSIONS: Record<Role, readonly Permission[]> = {
  viewer: ['read'],
  analyst: ['read', 'scans:start', 'findings:triage'],
  admin: [
    'read',
    'scans:start',
    'findings:triage',
    'targets:manage',
    'rules:manage',
    'webhooks:manage',
    'governance:manage',
  ],
}

interface MockAccount {
  user: User
  password: string
}

/** The team of whoever runs the mock server, so it may use the server's own access. */
export const MOCK_TEAM: User['workspace'] = {
  id: '52000000-0000-4000-8000-000000000001',
  kind: 'team',
  name: 'Acme',
  server_access: true,
}

function account(n: number, name: AccountName): MockAccount {
  const personal = name === 'personal'
  const email = `${name}@sentinel.dev`
  return {
    user: {
      id: `50000000-0000-4000-8000-${String(n).padStart(12, '0')}`,
      email,
      role: personal ? 'admin' : name,
      is_active: true,
      is_owner: personal || name === 'admin',
      workspace: personal
        ? {
            id: '52000000-0000-4000-8000-000000000002',
            kind: 'personal',
            name: email,
            server_access: false,
          }
        : MOCK_TEAM,
    },
    password: `sentinel-${name}`,
  }
}

export const MOCK_ACCOUNTS: Record<AccountName, MockAccount> = {
  admin: account(1, 'admin'),
  analyst: account(2, 'analyst'),
  viewer: account(3, 'viewer'),
  personal: account(4, 'personal'),
}

/** Long-lived tokens for tests, one per account. */
export const MOCK_TOKENS: Record<AccountName, string> = {
  admin: 'mock-token-admin',
  analyst: 'mock-token-analyst',
  viewer: 'mock-token-viewer',
  personal: 'mock-token-personal',
}

export const MOCK_TOKEN_EXPIRES_IN = 3600

/** token -> user email */
const sessions = new Map<string, string>()
/** Accounts created by signing up or accepting an invitation; cleared between tests. */
const registered = new Map<string, MockAccount>()
/** Passwords changed through POST /auth/me/password; cleared between tests. */
const changedPasswords = new Map<string, string>()
/** Roles changed through PATCH /users/{id}/role; cleared between tests. */
const changedRoles = new Map<string, Role>()
/** Emails removed through DELETE /users/{id}; cleared between tests. */
const removed = new Set<string>()
/** Open invitations by token; cleared between tests. */
const invites = new Map<string, Invite>()
let issued = 0
let created = 0

export function resetMockSessions(): void {
  sessions.clear()
  registered.clear()
  changedPasswords.clear()
  changedRoles.clear()
  removed.clear()
  invites.clear()
  issued = 0
  created = 0
  for (const name of Object.keys(MOCK_TOKENS) as AccountName[]) {
    sessions.set(MOCK_TOKENS[name], MOCK_ACCOUNTS[name].user.email)
  }
}
resetMockSessions()

function allAccounts(): MockAccount[] {
  return [...Object.values(MOCK_ACCOUNTS), ...registered.values()]
    .filter(({ user }) => !removed.has(user.email))
    .map(({ user, password }) => ({
      user: { ...user, role: changedRoles.get(user.email) ?? user.role },
      password: changedPasswords.get(user.email) ?? password,
    }))
}

export function findAccount(email: string): MockAccount | undefined {
  return allAccounts().find(({ user }) => user.email === email)
}

/** Everyone in a workspace, by email. */
export function teammates(workspaceId: string): User[] {
  return allAccounts()
    .map(({ user }) => user)
    .filter((user) => user.workspace.id === workspaceId)
    .sort((a, b) => a.email.localeCompare(b.email))
}

export function changeMockRole(user: User, role: Role): User {
  changedRoles.set(user.email, role)
  return { ...user, role }
}

/** Remove an account: every session it has ends. */
export function removeMockAccount(email: string): void {
  removed.add(email)
  for (const [token, owner] of sessions) {
    if (owner === email) sessions.delete(token)
  }
}

/** Invite someone to the mock team; an earlier invitation for the email is replaced. */
export function createMockInvite(email: string, role: Role): InviteCreated {
  for (const [token, invite] of invites) {
    if (invite.email === email) invites.delete(token)
  }
  created += 1
  const invite: Invite = {
    id: `53000000-0000-4000-8000-${String(created).padStart(12, '0')}`,
    email,
    role,
    created_at: new Date().toISOString(),
    expires_at: new Date(Date.now() + 7 * 86_400_000).toISOString(),
  }
  const token = `mock-invite-${String(created)}`
  invites.set(token, invite)
  return { ...invite, token }
}

/** Open invitations, newest first. */
export function mockInvites(): Invite[] {
  return [...invites.values()].reverse()
}

export function withdrawMockInvite(id: string): boolean {
  const match = [...invites].find(([, invite]) => invite.id === id)
  return match !== undefined && invites.delete(match[0])
}

export function findMockInvite(token: string): Invite | undefined {
  return invites.get(token)
}

/** Create the invited account in the mock team and use the invitation up. */
export function acceptMockInvite(token: string, invite: Invite, password: string): User | null {
  const user = addAccount(invite.email, password, {
    role: invite.role,
    is_owner: false,
    workspace: MOCK_TEAM,
  })
  if (user !== null) invites.delete(token)
  return user
}

/** Change a password and end the account's other sessions, as the backend does. */
export function changeMockPassword(email: string, password: string): string {
  changedPasswords.set(email, password)
  for (const [token, owner] of sessions) {
    if (owner === email) sessions.delete(token)
  }
  return issueToken(email)
}

/** Add an account. Returns null if the email is taken. */
function addAccount(
  email: string,
  password: string,
  place: Pick<User, 'role' | 'is_owner' | 'workspace'>,
): User | null {
  if (findAccount(email) !== undefined) return null
  const user: User = {
    id: `51000000-0000-4000-8000-${String(registered.size + 1).padStart(12, '0')}`,
    email,
    is_active: true,
    ...place,
  }
  registered.set(email, { user, password })
  return user
}

/** Sign up: a workspace of one's own, or a new team. Returns null if the email is taken. */
export function registerMockAccount(
  email: string,
  password: string,
  kind: AccountType,
  teamName: string,
): User | null {
  return addAccount(email, password, {
    role: 'admin',
    is_owner: true,
    workspace: {
      id: `54000000-0000-4000-8000-${String(registered.size + 1).padStart(12, '0')}`,
      kind,
      name: kind === 'team' ? teamName : email,
      server_access: false,
    },
  })
}

export function issueToken(email: string): string {
  issued += 1
  const token = `mock-session-${String(issued)}`
  sessions.set(token, email)
  return token
}

/** Make a token invalid, as if it had expired. */
export function expireToken(token: string): void {
  sessions.delete(token)
}

export function userForRequest(request: Request): User | null {
  const header = request.headers.get('Authorization') ?? ''
  const token = header.startsWith('Bearer ') ? header.slice('Bearer '.length) : ''
  const email = sessions.get(token)
  return email === undefined ? null : (findAccount(email)?.user ?? null)
}

/** As `permissions_for` in backend/app/auth/roles.py. */
export function hasPermission(user: User, permission: Permission): boolean {
  if (permission === 'users:manage') return user.is_owner && user.workspace.kind === 'team'
  if (permission === 'settings:read' || permission === 'server:use') {
    return user.role === 'admin' && user.workspace.server_access
  }
  return (
    (ROLE_PERMISSIONS[user.role as Role] as readonly Permission[] | undefined)?.includes(
      permission,
    ) ?? false
  )
}

/** Permission required by a request, `'authenticated'` for any signed-in user, or null if public. */
export function requiredPermission(
  method: string,
  pathname: string,
): Permission | 'authenticated' | null {
  const path = pathname.replace(/^.*\/api\/v1/, '')
  if (
    path === '/version' ||
    path === '/auth/login' ||
    path === '/auth/register' ||
    path === '/auth/options' ||
    path.startsWith('/auth/invites/')
  ) {
    return null
  }
  if (path === '/auth/me' || path === '/auth/me/password') return 'authenticated'
  if (path === '/settings' || path === '/plugins') return 'settings:read'
  if (path === '/api-keys' || path.startsWith('/api-keys/')) return 'authenticated'
  if (path.startsWith('/users') || path.startsWith('/invites')) return 'users:manage'
  if (path.startsWith('/kubernetes') || path.startsWith('/aws')) return 'server:use'
  if (path.startsWith('/webhooks')) return 'webhooks:manage'
  if (method === 'GET') return 'read'
  if (path.startsWith('/governance/')) return 'governance:manage'
  if (path === '/rules' || path.startsWith('/rules/')) return 'rules:manage'
  if (method === 'POST' && path === '/targets') return 'targets:manage'
  if ((method === 'PATCH' || method === 'DELETE') && path.startsWith('/targets/')) {
    return 'targets:manage'
  }
  if (method === 'POST' && path === '/scans') return 'scans:start'
  if (method === 'POST' && /^\/scans\/[^/]+\/cancel$/.test(path)) return 'scans:start'
  if (path.startsWith('/findings/')) return 'findings:triage'
  return 'read'
}

/** `Authorization` header for raw `fetch` calls in tests. */
export function authHeaders(name: AccountName = 'admin'): Record<string, string> {
  return { Authorization: `Bearer ${MOCK_TOKENS[name]}` }
}
