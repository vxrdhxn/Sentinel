/**
 * Friendly names for backend API types, derived from the generated `schema.d.ts`.
 *
 * Import API types from here rather than from `schema.d.ts` directly. If the backend
 * renames or removes a schema, these aliases stop compiling, so `npm run typecheck` and
 * the build fail instead of the app breaking at runtime.
 */
import type { components, operations, paths } from './schema.d.ts'

export type { components, operations, paths }

type Schemas = components['schemas']

// Findings
export type Finding = Schemas['FindingResponse']
export type Remediation = Schemas['RemediationResponse']
export type SecretType = Schemas['SecretType']
export type FindingList = Schemas['FindingListResponse']
export type FindingSource = Schemas['FindingSource']
export type FindingStatus = Schemas['FindingStatus']
export type Severity = Schemas['Severity']
export type Liveness = Schemas['Liveness']
export type FindingSummary = Schemas['FindingSummaryResponse']
export type FindingTrends = Schemas['FindingTrendsResponse']
export type FindingTrendDay = Schemas['FindingTrendDay']
export type FindingStatusUpdate = Schemas['FindingStatusUpdateRequest']
export type FindingOwnerUpdate = Schemas['FindingOwnerUpdateRequest']
export type FindingNoteCreate = Schemas['FindingNoteCreateRequest']

// Finding history
export type FindingEvent = Schemas['FindingEventResponse']
export type FindingEventList = Schemas['FindingEventListResponse']
export type FindingEventType = Schemas['FindingEventType']
export type VerificationStatus = Schemas['VerificationStatus']

// Targets
export type RepositoryTarget = Schemas['RepositoryTarget']
export type TargetUpdateRequest = Schemas['TargetUpdateRequest']
export type RepositoryProvider = Schemas['RepositoryProvider']
export type TargetList = Schemas['TargetListResponse']

// Scans
export type ScanCreateRequest = Schemas['ScanCreateRequest']
export type ScanOptions = Schemas['ScanOptions']
export type Scan = Schemas['ScanResponse']
export type ScanStatus = Schemas['ScanStatusResponse']
export type ScanList = Schemas['ScanListResponse']
export type ScanExecutionStatus = Schemas['ScanExecutionStatus']
export type ExposureLevel = Schemas['ExposureLevel']

// Detection rules (#136)
export type DetectionRule = Schemas['DetectionRule']
export type RuleList = Schemas['RuleListResponse']
export type RuleCreateRequest = Schemas['RuleCreateRequest']
export type RuleUpdateRequest = Schemas['RuleUpdateRequest']

// API keys (#144)
export type ApiKey = Schemas['ApiKeyResponse']
export type ApiKeyCreated = Schemas['ApiKeyCreatedResponse']
export type ApiKeyList = Schemas['ApiKeyListResponse']
export type ApiKeyCreateRequest = Schemas['ApiKeyCreateRequest']

export type RelatedFindings = Schemas['RelatedFindingsResponse']
export type FileContext = NonNullable<Finding['file_context']>

export type PlatformCheck = Schemas['PlatformCheckResponse']

export type KubernetesContexts = Schemas['ContextListResponse']
export type ClusterCheck = Schemas['ConnectionCheckResponse']
export type AwsProfiles = Schemas['AwsProfilesResponse']
export type AwsCheck = Schemas['AwsCheckResponse']

// Governance
export type GovernanceReport = Schemas['GovernanceReport']
export type PolicyReport = Schemas['PolicyReport']
export type GovernancePolicy = Schemas['PolicyResponse']
export type GovernancePolicyList = Schemas['PolicyListResponse']
export type PolicyCreateRequest = Schemas['PolicyCreateRequest']
export type PolicyUpdateRequest = Schemas['PolicyUpdateRequest']
export type PolicyKind = Schemas['PolicyKind']
export type FindingSourceName = Schemas['FindingSource']

export type AIAnalysis = Schemas['AIAnalysisResponse']
export type AIStatus = Schemas['AIStatusResponse']

// Settings
export type PluginList = Schemas['PluginListResponse']
export type PasswordChangeRequest = Schemas['PasswordChangeRequest']
export type ServerSettings = Schemas['ServerSettingsResponse']
export type SettingSection = Schemas['SettingSection']
export type SettingItem = Schemas['SettingItem']

// Webhooks (#150)
export type Webhook = Schemas['WebhookResponse']
export type WebhookCreated = Schemas['WebhookCreatedResponse']
export type WebhookList = Schemas['WebhookListResponse']
export type WebhookCreateRequest = Schemas['WebhookCreateRequest']
export type WebhookUpdateRequest = Schemas['WebhookUpdateRequest']
export type WebhookEvent = Schemas['WebhookEvent']

// Authentication
export type LoginRequest = Schemas['LoginRequest']
export type RegisterRequest = Schemas['RegisterRequest']
export type AuthOptions = Schemas['AuthOptionsResponse']
export type Token = Schemas['TokenResponse']
export type User = Schemas['UserResponse']
/** Personal: an account of one's own. Team: one of several people who share their data. */
export type AccountType = Schemas['WorkspaceKind']

// Teams
export type Role = Schemas['Role']
export type UserList = Schemas['UserListResponse']
export type Invite = Schemas['InviteResponse']
export type InviteCreated = Schemas['InviteCreatedResponse']
export type InviteList = Schemas['InviteListResponse']
export type InviteCreateRequest = Schemas['InviteCreateRequest']
export type InviteDetails = Schemas['InviteDetailsResponse']
export type InviteAcceptRequest = Schemas['InviteAcceptRequest']

// Errors
export type ValidationErrorResponse = Schemas['HTTPValidationError']

/** All API paths, e.g. `'/api/v1/findings'`. */
export type ApiPath = keyof paths
