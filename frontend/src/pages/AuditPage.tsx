import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { fetchDatasets } from '../api/datasets'
import { downloadAuditCsv, getAuditLogs, parseAuditTime, type AuditEvent } from '../api/audit'
import { ApiError, NETWORK_ERROR } from '../api/client'
import type { DatasetVersion } from '../api/types'
import { ErrorMessage } from '../components/ErrorMessage'
import { PageHeader } from '../components/PageHeader'
import { Table, type Column } from '../components/Table'
import { IconDownload } from '../components/icons'
import '../styles/audit.css'

const PAGE_SIZE = 50
/** Перегляд самого журналу теж пишеться в аудит і засмічує загальний список. */
const VIEW_ACTION = 'GET_AUDIT'

function resultTone(result: string): 'published' | 'attention' | 'danger' {
  const r = result.toUpperCase()
  if (r === 'SUCCESS' || r === 'OK') return 'published'
  if (r === 'CONFLICT' || r === 'PENDING') return 'attention'
  return 'danger'
}

function ResultBadge({ value }: { value: string }) {
  return (
    <span className={`badge badge--status badge--${resultTone(value)}`}>
      <span className="badge__dot" aria-hidden="true" />
      {value}
    </span>
  )
}

function formatTime(iso: string) {
  const d = parseAuditTime(iso)
  if (Number.isNaN(d.getTime())) return { date: iso, time: '' }
  return {
    date: d.toLocaleDateString('uk-UA'),
    time: d.toLocaleTimeString('uk-UA', { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
  }
}

const COLUMNS: Column<AuditEvent>[] = [
  {
    key: 'timestamp',
    header: 'Час',
    render: (e) => {
      const t = formatTime(e.timestamp)
      return (
        <span className="cell-two audit-time">
          {t.date}
          <small>{t.time}</small>
        </span>
      )
    },
  },
  { key: 'actor', header: 'Хто', render: (e) => <span className="audit-actor">{e.actor}</span> },
  { key: 'action', header: 'Дія', render: (e) => <code className="audit-action">{e.action}</code> },
  { key: 'object', header: 'Об’єкт', render: (e) => <span className="audit-object" title={e.object}>{e.object}</span> },
  { key: 'result', header: 'Результат', render: (e) => <ResultBadge value={e.result} /> },
]

export default function AuditPage() {
  const [params, setParams] = useSearchParams()
  const datasetParam = Number(params.get('dataset_id')) || undefined

  const [events, setEvents] = useState<AuditEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [actor, setActor] = useState('')
  const [action, setAction] = useState('')
  const [result, setResult] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [page, setPage] = useState(1)
  const [showViews, setShowViews] = useState(false)
  const [datasets, setDatasets] = useState<DatasetVersion[]>([])
  const [datasetsFailed, setDatasetsFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    fetchDatasets()
      .then((data) => { if (!cancelled) setDatasets(data) })
      .catch(() => { if (!cancelled) setDatasetsFailed(true) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    setEvents([])
    getAuditLogs(datasetParam)
      .then((data) => { if (!cancelled) setEvents(data) })
      .catch((e: unknown) => {
        if (cancelled) return
        setError(e instanceof ApiError ? e.message : NETWORK_ERROR)
      })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [datasetParam])

  const shown = useMemo(
    () => (showViews ? events : events.filter((e) => e.action !== VIEW_ACTION)),
    [events, showViews],
  )
  const actors = useMemo(() => [...new Set(shown.map((e) => e.actor))].sort(), [shown])
  const actions = useMemo(() => [...new Set(shown.map((e) => e.action))].sort(), [shown])
  const results = useMemo(() => [...new Set(shown.map((e) => e.result))].sort(), [shown])

  const filtered = useMemo(() => {
    const fromMs = from ? new Date(`${from}T00:00:00`).getTime() : null
    const toMs = to ? new Date(`${to}T23:59:59.999`).getTime() : null
    return shown.filter((e) => {
      if (actor && e.actor !== actor) return false
      if (action && e.action !== action) return false
      if (result && e.result !== result) return false
      const ts = parseAuditTime(e.timestamp).getTime()
      if (fromMs !== null && ts < fromMs) return false
      if (toMs !== null && ts > toMs) return false
      return true
    })
  }, [shown, actor, action, result, from, to])

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const current = Math.min(page, pages)
  const visible = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE)
  const hasFilters = Boolean(actor || action || result || from || to)

  function reset() {
    setActor(''); setAction(''); setResult(''); setFrom(''); setTo(''); setPage(1)
  }
  function selectDataset(value: string) {
    reset()
    setParams(value ? { dataset_id: value } : {})
  }
  function toggleViews(checked: boolean) {
    setShowViews(checked)
    if (!checked && action === VIEW_ACTION) setAction('')
    setPage(1)
  }
  const onChange = (set: (v: string) => void) => (v: string) => { set(v); setPage(1) }

  return (
    <div className="audit">
      <PageHeader
        title="Журнал аудиту"
        subtitle={datasetParam ? `Ланцюг подій набору #${datasetParam}` : 'Хто, коли, яка дія, над яким об’єктом і з яким результатом'}
      />

      {error && <ErrorMessage title="Не вдалося завантажити журнал">{error}</ErrorMessage>}

      <div className="audit-scope">
        <label className="filter-select-label">
          Набір даних
          <select className="filter-select" value={datasetParam ?? ''} onChange={(e) => selectDataset(e.target.value)}>
            <option value="">Увесь журнал</option>
            {datasetParam && !datasets.some((d) => d.dataset_id === datasetParam) && (
              <option value={datasetParam}>#{datasetParam}</option>
            )}
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>#{d.dataset_id} · {d.dataset_name || d.file_name}</option>
            ))}
          </select>
        </label>
        {datasetsFailed && <span className="cell-muted">Не вдалося завантажити список наборів</span>}
        {!datasetParam && (
          <label className="audit-views">
            <input type="checkbox" checked={showViews} onChange={(e) => toggleViews(e.target.checked)} />
            Показувати перегляди журналу ({VIEW_ACTION})
          </label>
        )}
      </div>

      <section className="card card--table-section">
        <div className="table-toolbar audit-toolbar">
          <div className="table-toolbar__filters">
            <label className="filter-select-label">
              Хто
              <select className="filter-select" value={actor} onChange={(e) => onChange(setActor)(e.target.value)}>
                <option value="">Усі</option>
                {actors.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
            </label>
            <label className="filter-select-label">
              Дія
              <select className="filter-select" value={action} onChange={(e) => onChange(setAction)(e.target.value)}>
                <option value="">Усі</option>
                {actions.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
            </label>
            <label className="filter-select-label">
              Результат
              <select className="filter-select" value={result} onChange={(e) => onChange(setResult)(e.target.value)}>
                <option value="">Усі</option>
                {results.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </label>
            <label className="filter-select-label">
              Від
              <input type="date" className="filter-select" value={from} max={to || undefined} onChange={(e) => onChange(setFrom)(e.target.value)} />
            </label>
            <label className="filter-select-label">
              До
              <input type="date" className="filter-select" value={to} min={from || undefined} onChange={(e) => onChange(setTo)(e.target.value)} />
            </label>
          </div>
          <div className="audit-toolbar__actions">
            <button type="button" className="btn btn--secondary btn--sm" onClick={reset} disabled={!hasFilters}>
              Скинути
            </button>
            <button
              type="button"
              className="btn btn--secondary btn--sm"
              onClick={() => downloadAuditCsv(filtered)}
              disabled={filtered.length === 0}
            >
              <IconDownload size={16} />
              Експорт CSV
            </button>
          </div>
        </div>

        <div className="audit-table">
          <Table
            columns={COLUMNS}
            rows={visible}
            getKey={(e) => e.id}
            emptyText={loading ? 'Завантаження…' : 'Подій не знайдено'}
          />
        </div>

        <div className="audit-footer">
          <span className="cell-muted">
            {filtered.length === shown.length
              ? `Усього подій: ${shown.length}`
              : `Показано ${filtered.length} з ${shown.length}`}
          </span>
          {pages > 1 && (
            <div className="audit-pager">
              <button type="button" className="btn btn--secondary btn--sm" disabled={current <= 1} onClick={() => setPage(current - 1)}>Назад</button>
              <span className="cell-muted">{current} / {pages}</span>
              <button type="button" className="btn btn--secondary btn--sm" disabled={current >= pages} onClick={() => setPage(current + 1)}>Далі</button>
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
