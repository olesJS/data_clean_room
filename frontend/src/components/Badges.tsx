import {
  EXCHANGE_STATUS_LABELS,
  LEGAL_BASIS_STATUS_LABELS,
  STATUS_LABELS,
  type DataClass,
  type ExchangeRequestStatus,
  type LegalBasisStatus,
  type VersionStatus,
} from '../api/types'
import { IconShield } from './icons'

/** Клас даних: пігулка з іконкою щита. Колір темнішає зі зростанням чутливості. */
export function ClassBadge({ value }: { value: DataClass | null | undefined }) {
  if (!value) return null
  return (
    <span className={`badge badge--class badge--${value.toLowerCase()}`}>
      <IconShield size={12} />
      {value}
    </span>
  )
}

const STATUS_MOD: Record<VersionStatus, string> = {
  Uploaded: 'uploaded',
  Profiled: 'profiled',
  'Needs attention': 'attention',
  Published: 'published',
  Expired: 'expired',
}

/** Статус версії: прямокутна мітка з крапкою (відрізняється від класу формою). */
export function StatusBadge({ value }: { value: VersionStatus }) {
  return (
    <span className={`badge badge--status badge--${STATUS_MOD[value]}`}>
      <span className="badge__dot" aria-hidden="true" />
      {STATUS_LABELS[value]}
    </span>
  )
}

const EXCHANGE_STATUS_MOD: Record<string, string> = {
  pending: 'attention',
  Requested: 'attention',
  approved: 'published',
  Approved: 'published',
  rejected: 'expired',
  Rejected: 'expired',
  downloaded: 'uploaded',
  Downloaded: 'uploaded',
  expired: 'expired',
  Expired: 'expired',
}

/** Статус запиту на обмін даними (UC-08 - UC-10, UC-13). */
export function ExchangeStatusBadge({ value }: { value: ExchangeRequestStatus | string }) {
  const mod = EXCHANGE_STATUS_MOD[value] ?? 'attention'
  return (
    <span className={`badge badge--status badge--${mod}`}>
      <span className="badge__dot" aria-hidden="true" />
      {EXCHANGE_STATUS_LABELS[value] ?? value}
    </span>
  )
}

const LEGAL_BASIS_STATUS_MOD: Record<string, string> = {
  active: 'published',
  revoked: 'expired',
  expired: 'attention',
  none: 'uploaded',
}

/** Статус правової підстави набору даних (UC-12). */
export function LegalBasisStatusBadge({ value }: { value: LegalBasisStatus | 'none' }) {
  const mod = LEGAL_BASIS_STATUS_MOD[value] ?? 'uploaded'
  return (
    <span className={`badge badge--status badge--${mod}`}>
      <span className="badge__dot" aria-hidden="true" />
      {LEGAL_BASIS_STATUS_LABELS[value] ?? value}
    </span>
  )
}

/** Повертає кількість повних днів до retention_until (від поточної дати UTC). */
function getDaysUntilRetention(retentionUntil: string | null | undefined): number | null {
  if (!retentionUntil) return null
  const datePart = retentionUntil.slice(0, 10)
  const targetMs = Date.parse(`${datePart}T00:00:00Z`)
  if (Number.isNaN(targetMs)) return null
  const now = new Date()
  const todayUtcMs = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())
  return Math.ceil((targetMs - todayUtcMs) / 86400000)
}

/** Відображення терміну зберігання (retention_until) з підсвіткою, якщо залишилось < 7 днів (UC-13). */
export function RetentionLabel({
  retentionUntil,
  isExpired = false,
}: {
  retentionUntil: string | null | undefined
  isExpired?: boolean
}) {
  if (!retentionUntil) {
    return <span className="cell-muted">—</span>
  }
  const formatted = new Date(retentionUntil).toLocaleDateString('uk-UA')
  if (isExpired) {
    return <span className="cell-muted" style={{ textDecoration: 'line-through' }}>{formatted}</span>
  }
  const daysLeft = getDaysUntilRetention(retentionUntil)
  const isExpiringSoon = daysLeft !== null && daysLeft < 7

  if (!isExpiringSoon) {
    return <span>{formatted}</span>
  }

  const hint =
    daysLeft < 0
      ? 'Термін зберігання минув'
      : daysLeft === 0
        ? 'Останній день'
        : `Залишилось ${daysLeft} дн.`

  return (
    <span
      className="retention-soon"
      style={{
        display: 'inline-flex',
        flexDirection: 'column',
        gap: '2px',
        color: '#b45309',
        fontWeight: 600,
      }}
      title="До завершення терміну зберігання залишилось менше 7 днів"
    >
      <span>{formatted}</span>
      <small
        style={{
          fontSize: '11px',
          fontWeight: 600,
          color: '#92400e',
          background: '#fef3c7',
          padding: '1px 6px',
          borderRadius: '4px',
          width: 'fit-content',
        }}
      >
        {hint}
      </small>
    </span>
  )
}

