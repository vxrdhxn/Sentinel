/**
 * TanStack Query hooks for every backend endpoint. Components use these hooks instead of
 * calling the client directly, so caching, invalidation and errors behave the same
 * everywhere. Failed calls reject with an `ApiError`.
 */
import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
  type UseQueryOptions,
} from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { api, unwrap } from './client.ts'
import type { ApiError } from './errors.ts'
import type { paths } from './schema.d.ts'
import type {
  ApiKeyCreateRequest,
  ApiKeyCreated,
  AIAnalysis,
  AIStatus,
  ApiKeyList,
  AuthOptions,
  AwsCheck,
  AwsProfiles,
  ClusterCheck,
  DetectionRule,
  Finding,
  FindingEvent,
  FindingEventList,
  FindingList,
  FindingNoteCreate,
  FindingOwnerUpdate,
  FindingStatusUpdate,
  FindingSummary,
  FindingTrends,
  GovernancePolicy,
  GovernancePolicyList,
  GovernanceReport,
  Invite,
  InviteAcceptRequest,
  InviteCreated,
  InviteCreateRequest,
  InviteDetails,
  InviteList,
  KubernetesContexts,
  PasswordChangeRequest,
  PluginList,
  PolicyCreateRequest,
  PolicyUpdateRequest,
  PlatformCheck,
  RegisterRequest,
  RelatedFindings,
  Remediation,
  RepositoryTarget,
  Role,
  RuleCreateRequest,
  RuleList,
  RuleUpdateRequest,
  Scan,
  ScanCreateRequest,
  ScanList,
  ScanStatus,
  ServerSettings,
  TargetList,
  Token,
  TargetUpdateRequest,
  User,
  UserList,
  Webhook,
  WebhookCreateRequest,
  WebhookCreated,
  WebhookList,
  WebhookUpdateRequest,
} from './types.ts'

// Parameter types come from API paths (not operation ids) so they stay stable if the
// backend renames operations.
export type FindingListParams = NonNullable<paths['/api/v1/findings']['get']['parameters']['query']>
export type ScanListParams = NonNullable<paths['/api/v1/scans']['get']['parameters']['query']>

type QueryOptions<T> = Omit<UseQueryOptions<T, ApiError>, 'queryKey' | 'queryFn'>

export const queryKeys = {
  findings: {
    all: ['findings'] as const,
    lists: ['findings', 'list'] as const,
    list: (params: FindingListParams) => ['findings', 'list', params] as const,
    detail: (findingId: string) => ['findings', 'detail', findingId] as const,
    events: (findingId: string) => ['findings', 'detail', findingId, 'events'] as const,
    remediation: (findingId: string) => ['findings', 'detail', findingId, 'remediation'] as const,
    related: (findingId: string) => ['findings', 'detail', findingId, 'related'] as const,
    ai: (findingId: string) => ['findings', 'detail', findingId, 'ai'] as const,
    aiStatus: () => ['findings', 'ai-status'] as const,
    summary: () => ['findings', 'summary'] as const,
    trends: (days: number) => ['findings', 'trends', days] as const,
  },
  auth: {
    me: () => ['auth', 'me'] as const,
    options: () => ['auth', 'options'] as const,
    invite: (token: string) => ['auth', 'invite', token] as const,
  },
  team: {
    people: ['team', 'people'] as const,
    invites: ['team', 'invites'] as const,
  },
  targets: {
    all: ['targets'] as const,
    list: () => ['targets', 'list'] as const,
    detail: (targetId: string) => ['targets', 'detail', targetId] as const,
  },
  rules: {
    all: ['rules'] as const,
  },
  apiKeys: {
    all: ['api-keys'] as const,
  },
  webhooks: {
    all: ['webhooks'] as const,
  },
  settings: {
    server: ['settings', 'server'] as const,
    plugins: ['settings', 'plugins'] as const,
  },
  aws: {
    profiles: ['aws', 'profiles'] as const,
  },
  kubernetes: {
    contexts: ['kubernetes', 'contexts'] as const,
  },
  governance: {
    all: ['governance'] as const,
    report: ['governance', 'report'] as const,
    policies: ['governance', 'policies'] as const,
  },
  scans: {
    all: ['scans'] as const,
    lists: ['scans', 'list'] as const,
    list: (params: ScanListParams) => ['scans', 'list', params] as const,
    detail: (scanId: string) => ['scans', 'detail', scanId] as const,
    platformCheck: (scanId: string) => ['scans', 'detail', scanId, 'platform-check'] as const,
  },
}

// Findings

export function useFindings(
  params: FindingListParams = {},
  options: QueryOptions<FindingList> = {},
) {
  return useQuery<FindingList, ApiError>({
    queryKey: queryKeys.findings.list(params),
    queryFn: ({ signal }) =>
      unwrap(api.GET('/api/v1/findings', { params: { query: params }, signal })),
    ...options,
  })
}

/** One finding. Until it arrives, a copy from a list the user has seen fills the page. */
export function useFinding(findingId: string, options: QueryOptions<Finding> = {}) {
  const queryClient = useQueryClient()
  return useQuery<Finding, ApiError>({
    queryKey: queryKeys.findings.detail(findingId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/findings/{finding_id}', {
          params: { path: { finding_id: findingId } },
          signal,
        }),
      ),
    enabled: findingId !== '',
    placeholderData: () =>
      queryClient
        .getQueriesData<FindingList>({ queryKey: queryKeys.findings.lists })
        .flatMap(([, list]) => list?.items ?? [])
        .find((finding) => finding.id === findingId),
    ...options,
  })
}

const findingPath = (findingId: string) => ({ params: { path: { finding_id: findingId } } })

export function useFindingEvents(findingId: string, options: QueryOptions<FindingEventList> = {}) {
  return useQuery<FindingEventList, ApiError>({
    queryKey: queryKeys.findings.events(findingId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/findings/{finding_id}/events', { ...findingPath(findingId), signal }),
      ),
    enabled: findingId !== '',
    ...options,
  })
}

/** How to fix a finding; changes with its status, so it lives under the finding's key. */
export function useFindingRemediation(findingId: string) {
  return useQuery<Remediation, ApiError>({
    queryKey: queryKeys.findings.remediation(findingId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/findings/{finding_id}/remediation', {
          ...findingPath(findingId),
          signal,
        }),
      ),
    enabled: findingId !== '',
  })
}

export function useAIStatus() {
  return useQuery<AIStatus, ApiError>({
    queryKey: queryKeys.findings.aiStatus(),
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/findings/ai-analysis/status', { signal })),
    staleTime: 5 * 60_000,
  })
}

/** The latest AI analysis of a finding; null when there is none. */
export function useAIAnalysis(findingId: string) {
  return useQuery<AIAnalysis | null, ApiError>({
    queryKey: queryKeys.findings.ai(findingId),
    queryFn: async ({ signal }) => {
      try {
        return await unwrap(
          api.GET('/api/v1/findings/{finding_id}/ai-analysis', {
            ...findingPath(findingId),
            signal,
          }),
        )
      } catch (error) {
        if ((error as ApiError).kind === 'not_found') return null
        throw error
      }
    },
    enabled: findingId !== '',
  })
}

/** Ask the AI provider to assess a finding (one API request on the server). */
export function useRequestAIAnalysis(findingId: string) {
  const queryClient = useQueryClient()
  return useMutation<AIAnalysis, ApiError, undefined>({
    mutationFn: () =>
      unwrap(api.POST('/api/v1/findings/{finding_id}/ai-analysis', findingPath(findingId))),
    onSuccess: (analysis) => {
      queryClient.setQueryData(queryKeys.findings.ai(findingId), analysis)
    },
  })
}

/** Other findings of the same secret value (context analysis). */
export function useRelatedFindings(findingId: string) {
  return useQuery<RelatedFindings, ApiError>({
    queryKey: queryKeys.findings.related(findingId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/findings/{finding_id}/related', {
          ...findingPath(findingId),
          signal,
        }),
      ),
    enabled: findingId !== '',
  })
}

export function useFindingSummary(options: QueryOptions<FindingSummary> = {}) {
  return useQuery<FindingSummary, ApiError>({
    queryKey: queryKeys.findings.summary(),
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/findings/summary', { signal })),
    ...options,
  })
}

/** Daily finding counts for the last `days` days, oldest first (#146). */
export function useFindingTrends(days: number) {
  return useQuery<FindingTrends, ApiError>({
    queryKey: queryKeys.findings.trends(days),
    queryFn: ({ signal }) =>
      unwrap(api.GET('/api/v1/findings/trends', { params: { query: { days } }, signal })),
    placeholderData: (previous) => previous,
  })
}

export type FindingCountParams = Omit<FindingListParams, 'limit' | 'offset'>

export interface FindingsExport {
  blob: Blob
  filename: string
  rows: number
  /** The export stopped at the server's row limit. */
  truncated: boolean
}

/** Every finding matching the filters, as a CSV file (#148). */
export function useExportFindings() {
  return useMutation<FindingsExport, ApiError, FindingCountParams>({
    mutationFn: async (params) => {
      const call = api.GET('/api/v1/findings/export', {
        params: { query: params },
        parseAs: 'blob',
      })
      const blob = await unwrap<Blob>(call)
      const { response } = await call
      const match = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')
      return {
        blob,
        filename: match?.[1] ?? 'sentinel-findings.csv',
        rows: Number(response.headers.get('X-Total-Count') ?? '0'),
        truncated: response.headers.get('X-Truncated') === 'true',
      }
    },
  })
}

/**
 * Findings matching any of several filter sets, which must not overlap: the newest `limit` of
 * each, and how many there are in all. The counting happens in the database, not the browser.
 */
export function useFindingsMatching(filters: readonly FindingCountParams[], limit: number) {
  return useQueries({
    queries: filters.map((params) => {
      const query: FindingListParams = { ...params, limit, offset: 0 }
      return {
        queryKey: queryKeys.findings.list(query),
        queryFn: ({ signal }: { signal: AbortSignal }) =>
          unwrap(api.GET('/api/v1/findings', { params: { query }, signal })),
      }
    }),
    combine: (results) => ({
      items: results.flatMap((result) => result.data?.items ?? []),
      total: results.reduce((sum, result) => sum + (result.data?.total ?? 0), 0),
      isPending: results.some((result) => result.isPending),
      isError: results.some((result) => result.isError),
      error: results.find((result) => result.isError)?.error ?? null,
      refetch: () => Promise.all(results.map((result) => result.refetch())),
    }),
  })
}

/** After a change: store the updated finding and refresh its history, lists and summary. */
function useRefreshFinding(findingId: string) {
  const queryClient = useQueryClient()
  return async (updated?: Finding) => {
    if (updated) queryClient.setQueryData(queryKeys.findings.detail(findingId), updated)
    await queryClient.invalidateQueries({ queryKey: queryKeys.findings.all })
  }
}

export function useChangeFindingStatus(findingId: string) {
  const refresh = useRefreshFinding(findingId)
  return useMutation<Finding, ApiError, FindingStatusUpdate>({
    mutationFn: (body) =>
      unwrap(
        api.PATCH('/api/v1/findings/{finding_id}/status', { ...findingPath(findingId), body }),
      ),
    onSuccess: (finding) => refresh(finding),
  })
}

export function useChangeFindingOwner(findingId: string) {
  const refresh = useRefreshFinding(findingId)
  return useMutation<Finding, ApiError, FindingOwnerUpdate>({
    mutationFn: (body) =>
      unwrap(api.PATCH('/api/v1/findings/{finding_id}/owner', { ...findingPath(findingId), body })),
    onSuccess: (finding) => refresh(finding),
  })
}

export function useAddFindingNote(findingId: string) {
  const refresh = useRefreshFinding(findingId)
  return useMutation<FindingEvent, ApiError, FindingNoteCreate>({
    mutationFn: (body) =>
      unwrap(api.POST('/api/v1/findings/{finding_id}/notes', { ...findingPath(findingId), body })),
    onSuccess: () => refresh(),
  })
}

// Targets

export function useTargets(options: QueryOptions<TargetList> = {}) {
  return useQuery<TargetList, ApiError>({
    queryKey: queryKeys.targets.list(),
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/targets', { signal })),
    ...options,
  })
}

export function useTarget(targetId: string, options: QueryOptions<RepositoryTarget> = {}) {
  return useQuery<RepositoryTarget, ApiError>({
    queryKey: queryKeys.targets.detail(targetId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/targets/{target_id}', {
          params: { path: { target_id: targetId } },
          signal,
        }),
      ),
    enabled: targetId !== '',
    ...options,
  })
}

export function useRegisterTarget() {
  const queryClient = useQueryClient()
  return useMutation<RepositoryTarget, ApiError, RepositoryTarget>({
    mutationFn: (target) => unwrap(api.POST('/api/v1/targets', { body: target })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.targets.all }),
  })
}

/** Change a target's provider, URL or default branch. */
export function useUpdateTarget(targetId: string) {
  const queryClient = useQueryClient()
  return useMutation<RepositoryTarget, ApiError, TargetUpdateRequest>({
    mutationFn: (body) =>
      unwrap(
        api.PATCH('/api/v1/targets/{target_id}', {
          params: { path: { target_id: targetId } },
          body,
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.targets.all }),
  })
}

/** Delete a target and its scan history; its findings are kept. */
export function useDeleteTarget() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (targetId) => {
      await unwrap(
        api.DELETE('/api/v1/targets/{target_id}', {
          params: { path: { target_id: targetId } },
        }),
      )
      return undefined
    },
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.targets.all }),
        queryClient.invalidateQueries({ queryKey: queryKeys.scans.all }),
        queryClient.invalidateQueries({ queryKey: queryKeys.findings.all }),
      ]),
  })
}

// Detection rules (#136)

export function useRules() {
  return useQuery<RuleList, ApiError>({
    queryKey: queryKeys.rules.all,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/rules', { signal })),
  })
}

export function useCreateRule() {
  const queryClient = useQueryClient()
  return useMutation<DetectionRule, ApiError, RuleCreateRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/rules', { body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.rules.all }),
  })
}

export function useUpdateRule(ruleId: string) {
  const queryClient = useQueryClient()
  return useMutation<DetectionRule, ApiError, RuleUpdateRequest>({
    mutationFn: (body) =>
      unwrap(api.PATCH('/api/v1/rules/{rule_id}', { params: { path: { rule_id: ruleId } }, body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.rules.all }),
  })
}

export function useDeleteRule() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (ruleId) => {
      await unwrap(api.DELETE('/api/v1/rules/{rule_id}', { params: { path: { rule_id: ruleId } } }))
      return undefined
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.rules.all }),
  })
}

// API keys (#144)

export function useApiKeys() {
  return useQuery<ApiKeyList, ApiError>({
    queryKey: queryKeys.apiKeys.all,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/api-keys', { signal })),
  })
}

export function useCreateApiKey() {
  const queryClient = useQueryClient()
  return useMutation<ApiKeyCreated, ApiError, ApiKeyCreateRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/api-keys', { body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.apiKeys.all }),
  })
}

export function useRevokeApiKey() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (keyId) => {
      await unwrap(api.DELETE('/api/v1/api-keys/{key_id}', { params: { path: { key_id: keyId } } }))
      return undefined
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.apiKeys.all }),
  })
}

// Governance

export function useGovernanceReport() {
  return useQuery<GovernanceReport, ApiError>({
    queryKey: queryKeys.governance.report,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/governance/report', { signal })),
  })
}

export function useGovernancePolicies() {
  return useQuery<GovernancePolicyList, ApiError>({
    queryKey: queryKeys.governance.policies,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/governance/policies', { signal })),
  })
}

function useInvalidateGovernance() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: queryKeys.governance.all })
}

export function useCreatePolicy() {
  const invalidate = useInvalidateGovernance()
  return useMutation<GovernancePolicy, ApiError, PolicyCreateRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/governance/policies', { body })),
    onSuccess: invalidate,
  })
}

export function useAddRecommendedPolicies() {
  const invalidate = useInvalidateGovernance()
  return useMutation<GovernancePolicyList, ApiError, undefined>({
    mutationFn: () => unwrap(api.POST('/api/v1/governance/policies/recommended')),
    onSuccess: invalidate,
  })
}

export function useUpdatePolicy() {
  const invalidate = useInvalidateGovernance()
  return useMutation<GovernancePolicy, ApiError, { id: string; body: PolicyUpdateRequest }>({
    mutationFn: ({ id, body }) =>
      unwrap(
        api.PATCH('/api/v1/governance/policies/{policy_id}', {
          params: { path: { policy_id: id } },
          body,
        }),
      ),
    onSuccess: invalidate,
  })
}

export function useDeletePolicy() {
  const invalidate = useInvalidateGovernance()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (id) => {
      await unwrap(
        api.DELETE('/api/v1/governance/policies/{policy_id}', {
          params: { path: { policy_id: id } },
        }),
      )
      return undefined
    },
    onSuccess: invalidate,
  })
}

// Kubernetes

/** Context names in the server's kubeconfig (admins). */
export function useKubernetesContexts(enabled: boolean) {
  return useQuery<KubernetesContexts, ApiError>({
    queryKey: queryKeys.kubernetes.contexts,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/kubernetes/contexts', { signal })),
    enabled,
  })
}

/** Connect to a cluster target and list what a scan would cover. */
export function useCheckCluster() {
  return useMutation<ClusterCheck, ApiError, string>({
    mutationFn: (targetId) =>
      unwrap(
        api.POST('/api/v1/kubernetes/targets/{target_id}/check', {
          params: { path: { target_id: targetId } },
        }),
      ),
  })
}

// AWS

/** Profile names in the server's AWS configuration (admins). */
export function useAwsProfiles(enabled: boolean) {
  return useQuery<AwsProfiles, ApiError>({
    queryKey: queryKeys.aws.profiles,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/aws/profiles', { signal })),
    enabled,
  })
}

/** Sign in to an AWS target's account and say what a scan could read. */
export function useCheckAws() {
  return useMutation<AwsCheck, ApiError, string>({
    mutationFn: (targetId) =>
      unwrap(
        api.POST('/api/v1/aws/targets/{target_id}/check', {
          params: { path: { target_id: targetId } },
        }),
      ),
  })
}

// Settings

/** Change your own password. Resolves with a new token; the current one stops working. */
export function useChangePassword() {
  return useMutation<Token, ApiError, PasswordChangeRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/auth/me/password', { body })),
  })
}

/** Installed plugins and whether they loaded (admins only). */
export function usePlugins() {
  return useQuery<PluginList, ApiError>({
    queryKey: queryKeys.settings.plugins,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/plugins', { signal })),
  })
}

/** The server's configuration (admins only). */
export function useServerSettings(options: QueryOptions<ServerSettings> = {}) {
  return useQuery<ServerSettings, ApiError>({
    queryKey: queryKeys.settings.server,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/settings', { signal })),
    ...options,
  })
}

// Team: only its owner may call these

export function useTeammates(enabled: boolean) {
  return useQuery<UserList, ApiError>({
    queryKey: queryKeys.team.people,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/users', { signal })),
    enabled,
  })
}

export function useChangeRole(userId: string) {
  const queryClient = useQueryClient()
  return useMutation<User, ApiError, Role>({
    mutationFn: (role) =>
      unwrap(
        api.PATCH('/api/v1/users/{user_id}/role', {
          params: { path: { user_id: userId } },
          body: { role },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.team.people }),
  })
}

export function useRemoveTeammate() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (userId) => {
      await unwrap(api.DELETE('/api/v1/users/{user_id}', { params: { path: { user_id: userId } } }))
      return undefined
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.team.people }),
  })
}

/** Invitations that can still be accepted. */
export function useInvites(enabled: boolean) {
  return useQuery<InviteList, ApiError>({
    queryKey: queryKeys.team.invites,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/invites', { signal })),
    enabled,
  })
}

export function useCreateInvite() {
  const queryClient = useQueryClient()
  return useMutation<InviteCreated, ApiError, InviteCreateRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/invites', { body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.team.invites }),
  })
}

export function useWithdrawInvite() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, Invite['id']>({
    mutationFn: async (inviteId) => {
      await unwrap(
        api.DELETE('/api/v1/invites/{invite_id}', { params: { path: { invite_id: inviteId } } }),
      )
      return undefined
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.team.invites }),
  })
}

// Webhooks (#150)

export function useWebhooks() {
  return useQuery<WebhookList, ApiError>({
    queryKey: queryKeys.webhooks.all,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/webhooks', { signal })),
  })
}

export function useCreateWebhook() {
  const queryClient = useQueryClient()
  return useMutation<WebhookCreated, ApiError, WebhookCreateRequest>({
    mutationFn: (body) => unwrap(api.POST('/api/v1/webhooks', { body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.webhooks.all }),
  })
}

export function useUpdateWebhook(webhookId: string) {
  const queryClient = useQueryClient()
  return useMutation<Webhook, ApiError, WebhookUpdateRequest>({
    mutationFn: (body) =>
      unwrap(
        api.PATCH('/api/v1/webhooks/{webhook_id}', {
          params: { path: { webhook_id: webhookId } },
          body,
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.webhooks.all }),
  })
}

export function useDeleteWebhook() {
  const queryClient = useQueryClient()
  return useMutation<undefined, ApiError, string>({
    mutationFn: async (webhookId) => {
      await unwrap(
        api.DELETE('/api/v1/webhooks/{webhook_id}', {
          params: { path: { webhook_id: webhookId } },
        }),
      )
      return undefined
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.webhooks.all }),
  })
}

/** Sends a `ping` event now; the stored last-delivery result comes back. */
export function useTestWebhook(webhookId: string) {
  const queryClient = useQueryClient()
  return useMutation<Webhook, ApiError, undefined>({
    mutationFn: () =>
      unwrap(
        api.POST('/api/v1/webhooks/{webhook_id}/test', {
          params: { path: { webhook_id: webhookId } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.webhooks.all }),
  })
}

// Scans

export function useScans(params: ScanListParams = {}, options: QueryOptions<ScanList> = {}) {
  return useQuery<ScanList, ApiError>({
    queryKey: queryKeys.scans.list(params),
    queryFn: ({ signal }) =>
      unwrap(api.GET('/api/v1/scans', { params: { query: params }, signal })),
    ...options,
  })
}

/** The Git platform push or pull request that started a scan; null when none did. */
export function useScanPlatformCheck(
  scanId: string,
  options: QueryOptions<PlatformCheck | null> = {},
) {
  return useQuery<PlatformCheck | null, ApiError>({
    queryKey: queryKeys.scans.platformCheck(scanId),
    queryFn: async ({ signal }) => {
      try {
        return await unwrap(
          api.GET('/api/v1/scans/{scan_id}/platform-check', {
            params: { path: { scan_id: scanId } },
            signal,
          }),
        )
      } catch (error) {
        if ((error as ApiError).kind === 'not_found') return null
        throw error
      }
    },
    enabled: scanId !== '',
    ...options,
  })
}

/**
 * Scan status. Pass `refetchInterval` in options to poll until the scan finishes. Until it
 * arrives, a copy from a list the user has seen fills the page.
 */
export function useScan(scanId: string, options: QueryOptions<ScanStatus> = {}) {
  const queryClient = useQueryClient()
  return useQuery<ScanStatus, ApiError>({
    queryKey: queryKeys.scans.detail(scanId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET('/api/v1/scans/{scan_id}', {
          params: { path: { scan_id: scanId } },
          signal,
        }),
      ),
    enabled: scanId !== '',
    placeholderData: () =>
      queryClient
        .getQueriesData<ScanList>({ queryKey: queryKeys.scans.lists })
        .flatMap(([, list]) => list?.items ?? [])
        .find((scan) => scan.scan_id === scanId),
    ...options,
  })
}

export function useStartScan() {
  const queryClient = useQueryClient()
  return useMutation<Scan, ApiError, ScanCreateRequest>({
    mutationFn: (request) => unwrap(api.POST('/api/v1/scans', { body: request })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.scans.all }),
  })
}

/** Cancel a pending or running scan; a finished scan fails with a 409 conflict. */
export function useCancelScan(scanId: string) {
  const queryClient = useQueryClient()
  return useMutation<ScanStatus, ApiError>({
    mutationFn: () =>
      unwrap(api.POST('/api/v1/scans/{scan_id}/cancel', { params: { path: { scan_id: scanId } } })),
    onSuccess: (scan) => {
      queryClient.setQueryData(queryKeys.scans.detail(scanId), scan)
      return queryClient.invalidateQueries({ queryKey: queryKeys.scans.all })
    },
  })
}

/**
 * Refresh what a scan changes (findings, governance and the scan history) when it finishes while
 * being watched, so the pages opened next do not show results from before it.
 */
export function useRefreshAfterScan(scan: ScanStatus | undefined) {
  const queryClient = useQueryClient()
  const wasActive = useRef(false)
  const finished = isScanFinished(scan)

  useEffect(() => {
    if (scan === undefined) return
    if (finished && wasActive.current) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.findings.all })
      void queryClient.invalidateQueries({ queryKey: queryKeys.governance.all })
      void queryClient.invalidateQueries({ queryKey: queryKeys.scans.lists })
    }
    wasActive.current = !finished
  }, [queryClient, scan, finished])
}

/** True once a scan has reached a final state; useful as a polling stop condition. */
export function isScanFinished(scan: Pick<ScanStatus, 'status'> | undefined): boolean {
  return scan?.status === 'completed' || scan?.status === 'failed' || scan?.status === 'cancelled'
}

// Authentication

/** Public: whether the sign-in screen may offer self-registration. */
export function useAuthOptions() {
  return useQuery<AuthOptions, ApiError>({
    queryKey: queryKeys.auth.options(),
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/auth/options', { signal })),
    staleTime: Infinity,
  })
}

/** Create a personal account or a new team. Fails with `forbidden` when self-registration is off. */
export async function registerAccount(body: RegisterRequest): Promise<User> {
  return unwrap(api.POST('/api/v1/auth/register', { body }))
}

/** What an invitation is for, before accepting it. Fails with `not_found` when it is no use. */
export function useInviteDetails(token: string) {
  return useQuery<InviteDetails, ApiError>({
    queryKey: queryKeys.auth.invite(token),
    queryFn: ({ signal }) =>
      unwrap(api.POST('/api/v1/auth/invites/lookup', { body: { token }, signal })),
    enabled: token !== '',
    // Accepting it uses it up: asking again would say so while the visitor is let in.
    staleTime: Infinity,
  })
}

/** Create the invited account in the team that sent the invitation. */
export async function acceptInvite(body: InviteAcceptRequest): Promise<User> {
  return unwrap(api.POST('/api/v1/auth/invites/accept', { body }))
}

/** The signed-in user. Fails with an `unauthorized` ApiError without a valid token. */
export async function fetchCurrentUser(signal?: AbortSignal): Promise<User> {
  return unwrap(api.GET('/api/v1/auth/me', { signal }))
}

/** Refreshes findings when any scan in a watched list finishes, so counts stay in step. */
export function useRefreshAfterScans(scans: ScanStatus[] | undefined) {
  const queryClient = useQueryClient()
  const activeBefore = useRef<string[]>([])

  useEffect(() => {
    if (scans === undefined) return
    const active = scans.filter((scan) => !isScanFinished(scan)).map((scan) => scan.scan_id)
    if (activeBefore.current.some((scanId) => !active.includes(scanId))) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.findings.all })
    }
    activeBefore.current = active
  }, [queryClient, scans])
}
