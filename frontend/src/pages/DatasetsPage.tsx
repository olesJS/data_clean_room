import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { fetchDatasets } from '../api/datasets'
import type { DatasetVersion, ExpireResult } from '../api/types'
import { useAuth } from '../auth/useAuth'
import { ClassBadge, RetentionLabel, StatusBadge } from '../components/Badges'
import { Button } from '../components/Button'
import { ErrorMessage } from '../components/ErrorMessage'
import { ExpireDatasetModal } from '../components/ExpireDatasetModal'
import { IconCheck, IconTrash, IconX } from '../components/icons'
import { QualityScore } from '../components/QualityScore'
import { Table, type Column } from '../components/Table'

const formatDate = (iso: string) => new Date(iso).toLocaleDateString('uk-UA')

export default function DatasetsPage() {
  const { role } = useAuth()
  const isSteward = role === 'DataSteward'

  const [rows, setRows] = useState<DatasetVersion[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [expireTarget, setExpireTarget] = useState<{ id: number; name: string } | null>(null)
  const [expireNotice, setExpireNotice] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    fetchDatasets()
      .then((data) => { if (!cancelled) setRows(data) })
      .catch((err: unknown) => { if (!cancelled) setError(err instanceof Error ? err.message : 'Не вдалося завантажити набори') })
    return () => { cancelled = true }
  }, [])

  const markDatasetExpiredLocally = (datasetId: number, expiredAt: string, expiredBy: string) => {
    setRows((prev) =>
      prev
        ? prev.map((row) =>
            row.dataset_id === datasetId
              ? { ...row, status: 'Expired', expired_at: expiredAt, expired_by: expiredBy }
              : row,
          )
        : prev,
    )
  }

  const handleExpired = (result: ExpireResult) => {
    const targetName = expireTarget?.name ?? `#${result.dataset_id}`
    markDatasetExpiredLocally(result.dataset_id, result.expired_at, result.expired_by)
    setExpireTarget(null)
    setExpireNotice(
      `Набір «${targetName}» видалено достроково (статус Expired). Переведено запитів: ${result.expired_requests.length}.`,
    )
  }

  const stats = useMemo(() => {
    const list = rows ?? []
    return {
      total: new Set(list.map((r) => r.dataset_id)).size,
      published: list.filter((r) => r.status === 'Published').length,
      attention: list.filter((r) => r.status === 'Needs attention').length,
      expired: list.filter((r) => r.status === 'Expired').length,
    }
  }, [rows])

  const columns = useMemo<Column<DatasetVersion>[]>(() => {
    const numberById = new Map((rows ?? []).map((r) => [r.id, r.version_number]))
    return [
      { key: 'id', header: 'ID', render: (r) => <span className="cell-muted">{r.dataset_id}</span> },
      {
        key: 'name',
        header: 'Назва набору',
        render: (r) => (
          <Link to={`/datasets/${r.dataset_id}`} className="cell-link" title="Перейти до звіту профілювання">
            <span className="cell-strong">{r.file_name}</span>
          </Link>
        ),
      },
      { key: 'format', header: 'Формат', render: (r) => <span className="cell-muted">{r.format}</span> },
      { key: 'class', header: 'Клас', render: (r) => <ClassBadge value={r.data_class} /> },
      {
        key: 'status',
        header: 'Статус версії',
        render: (r) => (
          <span className="cell-two">
            <StatusBadge value={r.status} />
            {r.status === 'Expired' && r.expired_at ? (
              <small className="cell-muted">Видалено: {formatDate(r.expired_at)}</small>
            ) : null}
          </span>
        ),
      },
      {
        key: 'retention',
        header: 'Термін зберігання',
        render: (r) => (
          <RetentionLabel retentionUntil={r.retention_until} isExpired={r.status === 'Expired'} />
        ),
      },
      { key: 'score', header: 'Quality Score', render: (r) => <QualityScore score={r.quality_score} /> },
      {
        key: 'version',
        header: 'Версія',
        render: (r) => (
          <span className="cell-two">
            <strong>v{r.version_number} · {r.parent_version_id === null ? 'оригінал' : 'очищена'}</strong>
            <small>{r.parent_version_id === null ? '—' : `← v${numberById.get(r.parent_version_id) ?? '?'}`}</small>
          </span>
        ),
      },
      { key: 'updated', header: 'Оновлено', render: (r) => <span className="cell-muted">{formatDate(r.updated_at)}</span> },
      {
        key: 'actions',
        header: 'Дії',
        render: (r) => {
          const isExpired = r.status === 'Expired'
          const canStewardExpire = isSteward && r.status === 'Published'
          return (
            <div style={{ display: 'flex', gap: 'var(--space-2)', alignItems: 'center', flexWrap: 'wrap' }}>
              <Link to={`/datasets/${r.dataset_id}`} className="btn btn--secondary btn--sm">
                Профіль
              </Link>
              <Link to={`/catalog/${r.dataset_id}`} className="btn btn--secondary btn--sm">
                Картка
              </Link>
              {canStewardExpire && (
                <Button
                  variant="secondary"
                  onClick={() => setExpireTarget({ id: r.dataset_id, name: r.dataset_name || r.file_name })}
                  style={{ padding: '4px 10px', fontSize: '12px', color: 'var(--color-danger)', borderColor: 'var(--color-danger)' }}
                  title="Достроково видалити файли набору (UC-13)"
                >
                  <IconTrash size={13} />
                  <span>Видалити зараз</span>
                </Button>
              )}
              {isExpired && (
                <span className="badge badge--status badge--expired" title="Файли видалено; доступні лише метадані">
                  <span className="badge__dot" aria-hidden="true" />
                  Видалено
                </span>
              )}
            </div>
          )
        },
      },
    ]
  }, [rows, isSteward])

  const loaded = rows !== null
  const empty = loaded && rows.length === 0

  return (
    <>
      <div className="page-header page-header--row">
        <div className="page-header">
          <h1>{isSteward ? 'Набори даних (контроль зберігання)' : 'Мої набори даних'}</h1>
          <p className="subtitle">
            {isSteward
              ? 'Перегляд усіх наборів, контроль термінів зберігання та дострокове видалення (UC-13)'
              : 'Усі набори, їх клас, термін зберігання, версії та статуси'}
          </p>
        </div>
        {!isSteward && !empty && <Link className="btn" to="/upload">Імпортувати дані</Link>}
      </div>

      <div className="stats stats--4cols">
        <div className="stat"><span className="stat__label">Усього наборів</span><span className="stat__value">{stats.total}</span></div>
        <div className="stat"><span className="stat__label">Опубліковано (версії)</span><span className="stat__value stat__value--ok">{stats.published}</span></div>
        <div className="stat"><span className="stat__label">Потребують уваги (версії)</span><span className="stat__value stat__value--warn">{stats.attention}</span></div>
        <div className="stat"><span className="stat__label">Видалено (Expired)</span><span className="stat__value">{stats.expired}</span></div>
      </div>

      {expireNotice && (
        <div className="alert alert--success" style={{ marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <IconCheck size={16} />
            <span>{expireNotice}</span>
          </div>
          <button type="button" className="alert-close" onClick={() => setExpireNotice(null)} aria-label="Закрити">
            <IconX size={14} />
          </button>
        </div>
      )}

      {error && <ErrorMessage title="Не вдалося завантажити список">{error}</ErrorMessage>}
      {!error && !loaded && <p className="subtitle">Завантаження…</p>}
      {empty && (
        <div className="empty">
          <h2>Ще немає наборів даних</h2>
          {isSteward ? (
            <p>У системі поки немає завантажених наборів даних.</p>
          ) : (
            <>
              <p>Імпортуйте перший файл CSV або JSON, щоб побачити його профіль і Quality Score</p>
              <Link className="btn" to="/upload">Імпортувати дані</Link>
            </>
          )}
        </div>
      )}
      {loaded && !empty && (
        <>
          <Table columns={columns} rows={rows} getKey={(r) => r.id} />
          <p className="caption">Примітки: ≥80 — «Висока якість», 50–79 — «Середня якість», &lt;50 — «Низька якість». Термін зберігання &lt; 7 днів підсвічується.</p>
        </>
      )}

      {expireTarget && (
        <ExpireDatasetModal
          datasetId={expireTarget.id}
          datasetName={expireTarget.name}
          onClose={() => setExpireTarget(null)}
          onExpired={handleExpired}
          onAlreadyExpired={(dId) => {
            markDatasetExpiredLocally(dId, new Date().toISOString(), 'scheduler')
          }}
        />
      )}
    </>
  )
}
