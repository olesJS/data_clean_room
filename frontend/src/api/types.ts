export type Role = 'DataProvider' | 'DataConsumer' | 'DataSteward'

export const ROLE_LABELS: Record<Role, string> = {
  DataProvider: 'Data Provider',
  DataConsumer: 'Data Consumer',
  DataSteward: 'Data Steward',
}

export interface LoginResponse {
  access_token: string
  token_type: string
  role: Role
}

export interface User {
  id: number
  email: string
  role: Role
}

export type DataClass = 'Internal' | 'Confidential' | 'Personal'
export type VersionStatus = 'Uploaded' | 'Profiled' | 'Needs attention' | 'Published' | 'Expired'

export const STATUS_LABELS: Record<VersionStatus, string> = {
  Uploaded: 'Завантажено',
  Profiled: 'Профільовано',
  'Needs attention': 'Потребує уваги',
  Published: 'Опубліковано',
  Expired: 'Видалено (термін зберігання минув)',
}

/**
 * Одна версія набору. Форма відповіді GET /datasets ПРИПУЩЕНА, її треба узгодити з D.
 * Очищена версія посилається на оригінал через parent_version_id.
 */
export interface DatasetVersion {
  id: number
  dataset_id: number
  dataset_name: string
  file_name: string
  format: 'CSV' | 'JSON'
  data_class: DataClass
  status: VersionStatus
  quality_score: number | null
  version_number: number
  parent_version_id: number | null
  updated_at: string
  retention_until?: string | null
  published_at?: string | null
  expired_at?: string | null
  expired_by?: string | null
  uploaded_by?: string
  columns?: Record<string, string>
  description?: string | null
  column_semantics?: Record<string, string> | null
}

export interface UploadResult {
  id?: number
  dataset_id?: number
  [key: string]: unknown
}

export interface ColumnHistogram {
  bins: string[]
  counts: number[]
}

export type ColumnDataType = 'string' | 'numeric' | 'datetime' | 'boolean'

export interface ColumnProfile {
  name: string
  type: ColumnDataType
  null_count: number
  null_percentage: number
  unique_count: number
  is_pii: boolean
  pii_type: string | null
  pii_confidence: number | null
  min: number | string | null
  max: number | string | null
  mean: number | null
  outliers_count: number
  histogram: ColumnHistogram | null
}

export interface DatasetProfileSummary {
  total_rows: number
  total_columns: number
  duplicate_rows_count: number
  rules_violated_count: number
}

export interface DatasetProfileResponse {
  dataset_id: number
  dataset_name: string
  data_class: DataClass
  quality_score: number
  summary: DatasetProfileSummary
  columns: ColumnProfile[]
}

// ─── PII scan types ───────────────────────────────────────────────────────────

export type PiiType =
  | 'person_name'
  | 'ipn'
  | 'passport'
  | 'iban'
  | 'card'
  | 'email'
  | 'phone'
  | 'address'
  | 'birth_date'
  | null

/** Знахідка PII для однієї колонки набору даних. */
export interface PiiFinding {
  column_name: string
  pii_type: PiiType
  confidence: number
  sample_masked: string | null
  detection_method: string
  /** null = очікує підтвердження, true = підтверджено, false = відхилено */
  user_confirmed: boolean | null
  corrected_pii_type?: PiiType
}

/** Тіло запиту PATCH /api/datasets/:id/pii/:column для підтвердження/виправлення. */
export interface PiiUpdatePayload {
  user_confirmed: boolean
  corrected_pii_type?: PiiType
}

/** Відповідь GET /api/datasets/:id/pii */
export interface PiiScanResponse {
  dataset_id: number
  dataset_name: string
  data_class: DataClass
  pii_columns_count: number
  total_columns: number
  findings: PiiFinding[]
}

// ─── Quality Rules & Violations types (SCRUM-49) ──────────────────────────────

export type QualityAction = 'reject' | 'flag' | 'block'

export interface QualityRule {
  column: string // '*' для перевірок усього рядка
  condition: string // "between(0, 120)", "> 0", "email", "not_null", "<= today"
  action: QualityAction
  description: string
}

export interface QualityViolation {
  column: string
  condition: string
  action: QualityAction
  violation_count: number
  is_blocking: boolean
  message?: string
  violating_indices?: number[] | null // віддається лише за ?include_indices=true, екран не використовує
}

export interface QualityReport {
  dataset_id: number
  score: number
  total_rows: number
  unique_violating_rows: number
  can_publish: boolean
  has_blocking_violations: boolean
  action_counts: Record<QualityAction, number>
  duplicated_rows_count?: number
  summary?: { duplicate_rows_count?: number }
  violations: QualityViolation[]
}

// ─── Sprint 3: Анонімізація «до/після» (UC-06, SCRUM-61) ───────────────────────

export type AnonymizationMethodName = 'mask' | 'generalize' | 'hmac' | 'redact'

export const ANONYMIZATION_METHOD_LABELS: Record<AnonymizationMethodName, string> = {
  mask: 'Маскування (***)',
  generalize: 'Узагальнення',
  hmac: 'HMAC (псевдонімізація)',
  redact: 'Видалення колонки',
}

export interface AnonymizationColumn {
  column_name: string
  pii_type: string
  method: AnonymizationMethodName
}

export interface AnonymizationPreviewRow {
  row_index: number
  original: Record<string, string>
  anonymized: Record<string, string>
}

export interface AnonymizationPreview {
  dataset_id: number
  dataset_name?: string
  pii_columns_count: number
  estimated_class?: DataClass
  hmac_requires_legal_basis?: boolean
  method_counts?: Record<string, number>
  columns: AnonymizationColumn[]
  sample_rows?: Record<string, string>[]
  preview_pairs?: AnonymizationPreviewRow[]
}

export interface AnonymizedVersion {
  dataset_id: number
  version_id?: number
  version_number?: number
  kind: 'clean'
  file_name?: string
  row_count: number
  sha256: string
  data_class?: DataClass
  status?: string
  applied_columns?: string[] | Record<string, string>
  created_at: string
}

// ─── Sprint 3: Правові підстави та Обмін даними (UC-07 – UC-10, UC-12) ─────────

export type LegalBasisType = 'consent' | 'contract' | 'law'
export type LegalBasisPurpose = 'analytics' | 'research' | 'reporting' | 'publication'

export const LEGAL_BASIS_TYPE_LABELS: Record<LegalBasisType, string> = {
  consent: 'Згода суб’єкта (consent)',
  contract: 'Договір (contract)',
  law: 'Закон / обов’язок (law)',
}

export const LEGAL_BASIS_PURPOSE_LABELS: Record<LegalBasisPurpose, string> = {
  analytics: 'Аналітика (analytics)',
  research: 'Наукові дослідження (research)',
  reporting: 'Звітність (reporting)',
  publication: 'Публікація (publication)',
}

export interface LegalBasis {
  id: string
  dataset_id: number
  type: LegalBasisType
  document_ref: string
  date: string
  purpose: LegalBasisPurpose
  valid_until: string | null
  entered_by: number
  created_at: string
  revoked_at: string | null
  revoked_by: number | null
  revoked_reason: string | null
  is_active: boolean
}

export interface LegalBasisCreatePayload {
  type: LegalBasisType
  document_ref: string
  date: string
  purpose: LegalBasisPurpose
  valid_until?: string | null
}

export interface AnonymizationAppliedMethod {
  column: string
  method: string
}

export interface CatalogItem {
  id: number
  name: string
  description?: string | null
  data_class: DataClass | null
  row_count: number
  quality_score: number | null
  anonymization_methods: AnonymizationAppliedMethod[]
  uploaded_by: string
  created_at: string | null
  published_at?: string | null
  retention_until?: string | null
  legal_basis_status?: LegalBasisStatus | 'none'
  column_count?: number
  status?: 'uploaded' | 'published' | 'expired'
  expired_at?: string | null
}

// ─── Sprint 4: Картка набору в каталозі (UC-12, SCRUM-76 / SCRUM-84) ───────────

export type DatasetStatus = 'uploaded' | 'published' | 'expired'
export type LegalBasisStatus = 'active' | 'revoked' | 'expired'

export const LEGAL_BASIS_STATUS_LABELS: Record<LegalBasisStatus | 'none', string> = {
  active: 'Чинна',
  revoked: 'Відкликана',
  expired: 'Прострочена',
  none: 'Без підстави',
}

export interface DatasetCardColumn {
  name: string
  type: string
  semantics: string | null
  method: string | null
}

export interface DatasetCardLegalBasis {
  id: string
  type: LegalBasisType
  purpose: LegalBasisPurpose
  date: string
  valid_until: string | null
  status: LegalBasisStatus
  revoked_at: string | null
}

export interface DatasetCardVersion {
  kind: 'raw' | 'clean'
  row_count: number
  created_at: string
  methods?: AnonymizationAppliedMethod[]
}

export interface DatasetCard {
  id: number
  name: string
  description: string | null
  status: DatasetStatus
  data_class: DataClass | null
  quality_score: number | null
  row_count: number
  file_type: 'csv' | 'json'
  uploaded_by: string
  created_at: string
  published_at: string | null
  retention_until: string | null
  expired_at: string | null
  columns: DatasetCardColumn[]
  legal_basis: DatasetCardLegalBasis[]
  versions: DatasetCardVersion[]
  anonymization_methods: AnonymizationAppliedMethod[]
}

export interface DatasetMetadataUpdate {
  description?: string | null
  column_semantics?: Record<string, string> | null
}

export interface DatasetMetadataResponse {
  id: number
  description: string | null
  column_semantics: Record<string, string> | null
}

export type ExchangeRequestStatus =
  | 'pending'
  | 'approved'
  | 'rejected'
  | 'downloaded'
  | 'expired'
  | 'Requested'
  | 'Approved'
  | 'Rejected'
  | 'Downloaded'
  | 'Expired'

export const EXCHANGE_STATUS_LABELS: Record<string, string> = {
  pending: 'Очікує рішення',
  approved: 'Схвалено',
  rejected: 'Відхилено',
  downloaded: 'Завантажено',
  expired: 'Видалено (термін зберігання минув)',
  Requested: 'Очікує рішення',
  Approved: 'Схвалено',
  Rejected: 'Відхилено',
  Downloaded: 'Завантажено',
  Expired: 'Видалено (термін зберігання минув)',
}

export interface ExchangeRequest {
  id: number
  dataset_id: number
  dataset_name?: string | null
  dataset_class?: DataClass | null
  consumer_id?: number
  consumer_email?: string | null
  purpose: string
  status: ExchangeRequestStatus | string
  review_comment?: string | null
  created_at?: string | null
  reviewed_at?: string | null
  access_until?: string | null
}

export interface CreateExchangeRequestPayload {
  dataset_id: number
  purpose: string
}

export interface ReviewExchangeRequestPayload {
  comment?: string | null
}

// ─── Sprint 3: Публікація та ворота безпеки (UC-07, SCRUM-62) ──────────────────

export interface PublicationReason {
  code: string
  short_code: string
  message: string
  columns?: string[]
  legal_basis_reason?: string
}

export interface PublicationCheck {
  allowed: boolean
  reasons: PublicationReason[]
  new_class: DataClass
  hmac_columns: string[]
  missing_columns: string[]
  clean_version_id: number | null
}

export interface PublishResult {
  dataset_id: number
  status: string
  data_class: DataClass
  published_at: string
  published_by: string
  retention_until: string
  gate: PublicationCheck
}

// ─── Sprint 4: Видалення після терміну (UC-13, SCRUM-76 / SCRUM-86) ───────────

export interface ExpireResult {
  dataset_id: number
  status: 'expired'
  expired_at: string
  expired_by: string
  deleted_versions: { version_id: number; kind: 'raw' | 'clean' }[]
  expired_requests: number[]
}

