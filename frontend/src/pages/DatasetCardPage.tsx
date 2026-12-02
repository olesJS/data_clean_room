// frontend/src/pages/DatasetCardPage.tsx
// Картка набору даних у каталозі (UC-12, SCRUM-76 / SCRUM-84).
// Маршрут: /catalog/:id.

import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createExchangeRequest, fetchDatasetCard } from '../api/exchange'
import {
  LEGAL_BASIS_PURPOSE_LABELS,
  LEGAL_BASIS_TYPE_LABELS,
  type DatasetCard,
  type ExpireResult,
  type LegalBasisPurpose,
} from '../api/types'
import { useAuth } from '../auth/useAuth'
import { ClassBadge, LegalBasisStatusBadge, RetentionLabel } from '../components/Badges'
import { Button } from '../components/Button'
import { ErrorMessage } from '../components/ErrorMessage'
import { ExpireDatasetModal } from '../components/ExpireDatasetModal'
import { QualityScore } from '../components/QualityScore'
import {
  IconAlert,
  IconArrowLeft,
  IconCheck,
  IconClock,
  IconFileText,
  IconLayers,
  IconRefresh,
  IconShield,
  IconTrash,
  IconX,
} from '../components/icons'

const PURPOSES: LegalBasisPurpose[] = ['analytics', 'research', 'reporting', 'publication']

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return isNaN(d.getTime()) ? iso : d.toLocaleDateString('uk-UA')
}

function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return isNaN(d.getTime()) ? iso : d.toLocaleString('uk-UA')
}

export default function DatasetCardPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { role, email } = useAuth()
  const isConsumer = role === 'DataConsumer'
  const isSteward = role === 'DataSteward'

  const [card, setCard] = useState<DatasetCard | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // UC-13: Early Expire Modal State (DataSteward only)
  const [expireModalOpen, setExpireModalOpen] = useState(false)
  const [expireNotice, setExpireNotice] = useState<string | null>(null)

  // Request Access Modal State
  const [requestModalOpen, setRequestModalOpen] = useState(false)
  const [selectedPurpose, setSelectedPurpose] = useState<LegalBasisPurpose>('analytics')
  const [purposeDetails, setPurposeDetails] = useState('')
  const [requestSubmitting, setRequestSubmitting] = useState(false)
  const [requestError, setRequestError] = useState<string | null>(null)
  const [requestSuccess, setRequestSuccess] = useState<string | null>(null)

  const loadCard = useCallback(async () => {
    if (!id) return
    setLoading(true)
    setError(null)
    try {
      const data = await fetchDatasetCard(id)
      setCard(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не вдалося завантажити картку набору')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    loadCard()
  }, [loadCard])

  const openRequestModal = () => {
    setSelectedPurpose('analytics')
    setPurposeDetails('')
    setRequestError(null)
    setRequestSuccess(null)
    setRequestModalOpen(true)
  }

  const closeRequestModal = () => {
    if (requestSubmitting) return
    setRequestModalOpen(false)
    setPurposeDetails('')
    setRequestError(null)
    setRequestSuccess(null)
  }

  const handleSendRequest = async () => {
    if (!card) return
    setRequestSubmitting(true)
    setRequestError(null)
    try {
      const finalPurpose = purposeDetails.trim()
        ? `${selectedPurpose}: ${purposeDetails.trim()}`
        : `Цільове використання: ${selectedPurpose} (обробка згідно з регламентом)`
      await createExchangeRequest(card.id, finalPurpose)
      setRequestSuccess(`Запит на доступ до набору «${card.name}» успішно надіслано!`)
    } catch (err) {
      setRequestError(err instanceof Error ? err.message : 'Не вдалося надіслати запит на доступ')
    } finally {
      setRequestSubmitting(false)
    }
  }

  if (loading) {
    return (
      <div className="dataset-card-page" style={{ padding: 'var(--space-6) 0' }}>
        <div className="empty" style={{ minHeight: '300px' }}>
          <p>Завантаження картки набору даних...</p>
        </div>
      </div>
    )
  }

  if (error || !card) {
    return (
      <div className="dataset-card-page" style={{ padding: 'var(--space-6) 0' }}>
        <button
          type="button"
          onClick={() => navigate('/catalog')}
          className="btn btn--secondary"
          style={{ marginBottom: 'var(--space-4)', display: 'inline-flex', alignItems: 'center', gap: 'var(--space-2)' }}
        >
          <IconArrowLeft size={16} />
          <span>До каталогу</span>
        </button>
        <ErrorMessage title="Картка набору недоступна">
          {error ?? 'Набір даних не знайдено або термін його зберігання минув.'}
        </ErrorMessage>
      </div>
    )
  }

  const isExpired = card.status === 'expired'
  const isUnpublished = card.status === 'uploaded'
  const isOwner = role === 'DataProvider' && Boolean(email) && card.uploaded_by === email

  const handleExpired = (result: ExpireResult) => {
    setCard((prev) =>
      prev ? { ...prev, status: 'expired', expired_at: result.expired_at } : prev,
    )
    setExpireModalOpen(false)
    setExpireNotice('Файли набору видалено достроково. Метадані та аудит збережено.')
  }

  return (
    <div className="dataset-card-page" style={{ paddingBottom: 'var(--space-8)' }}>
      {/* Навігація назад */}
      <div style={{ marginBottom: 'var(--space-4)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Link
          to="/catalog"
          className="btn btn--secondary btn--sm"
          style={{ display: 'inline-flex', alignItems: 'center', gap: 'var(--space-2)' }}
        >
          <IconArrowLeft size={14} />
          <span>Назад до каталогу</span>
        </Link>
        <Button variant="secondary" onClick={loadCard} disabled={loading} title="Оновити дані">
          <IconRefresh size={14} className={loading ? 'icon-spin' : ''} />
          <span>Оновити</span>
        </Button>
      </div>

      {/* Повідомлення після дострокового видалення */}
      {expireNotice && (
        <div className="alert alert--success" style={{ marginBottom: 'var(--space-5)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <IconCheck size={16} />
            <span>{expireNotice}</span>
          </div>
          <button type="button" className="alert-close" onClick={() => setExpireNotice(null)} aria-label="Закрити">
            <IconX size={14} />
          </button>
        </div>
      )}

      {/* Попередження про термін зберігання, що минув */}
      {isExpired && (
        <div
          className="alert alert--warning"
          style={{ marginBottom: 'var(--space-5)', display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}
          role="status"
        >
          <IconClock size={20} style={{ flexShrink: 0 }} />
          <div>
            <strong>Термін зберігання цього набору минув.</strong>
            <p style={{ margin: '2px 0 0', fontSize: '13px' }}>
              Файли набору видалено зі сховища {card.expired_at ? formatDateTime(card.expired_at) : 'після завершення терміну зберігання'}.
              Збережено метадані та історію для забезпечення простежуваності (data lineage).
            </p>
          </div>
        </div>
      )}

      {/* Заголовна картка набору */}
      <div className="card" style={{ padding: 'var(--space-6)', marginBottom: 'var(--space-6)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', flexWrap: 'wrap', marginBottom: 'var(--space-2)' }}>
              <h1 style={{ margin: 0, fontSize: '24px', fontWeight: 700, color: 'var(--color-primary)' }}>
                {card.name}
              </h1>
              <span
                className="badge"
                style={{
                  background: 'var(--color-light)',
                  border: '1px solid var(--color-line)',
                  color: 'var(--color-neutral)',
                  fontWeight: 600,
                  fontSize: '11px',
                }}
              >
                {card.file_type.toUpperCase()}
              </span>
              <ClassBadge value={card.data_class} />
              {isExpired ? (
                <span className="badge badge--status badge--expired">
                  <span className="badge__dot" aria-hidden="true" />
                  Видалено (термін зберігання минув)
                </span>
              ) : isUnpublished ? (
                <span className="badge badge--status badge--uploaded">
                  <span className="badge__dot" aria-hidden="true" />
                  Не опубліковано
                </span>
              ) : (
                <span className="badge badge--status badge--published">
                  <span className="badge__dot" aria-hidden="true" />
                  Опубліковано
                </span>
              )}
            </div>
            <p style={{ margin: 0, color: 'var(--color-text-muted)', fontSize: '14px' }}>
              Власник: <strong>{card.uploaded_by}</strong> ·{' '}
              {isUnpublished
                ? `Завантажено: ${formatDate(card.created_at)}`
                : `Опубліковано: ${formatDate(card.published_at ?? card.created_at)}`}
            </p>
          </div>

          <div style={{ display: 'flex', gap: 'var(--space-3)', alignItems: 'center' }}>
            {isConsumer && card.status === 'published' && (
              <Button variant="primary" onClick={openRequestModal} style={{ padding: '10px 20px', fontSize: '15px' }}>
                Подати запит на доступ
              </Button>
            )}
            {isOwner && (
              <Link to={`/datasets/${card.id}`} className="btn btn--secondary btn--sm">
                До профілю набору
              </Link>
            )}
            {isSteward && (
              <>
                <div className="steward-badge-note">
                  <IconShield size={14} />
                  <span>Режим Data Steward (метадані)</span>
                </div>
                {card.status === 'published' && (
                  <Button
                    variant="secondary"
                    onClick={() => setExpireModalOpen(true)}
                    style={{ color: 'var(--color-danger)', borderColor: 'var(--color-danger)' }}
                  >
                    <IconTrash size={14} />
                    <span>Видалити зараз</span>
                  </Button>
                )}
              </>
            )}
          </div>
        </div>

        {/* Опис набору */}
        <div style={{ marginTop: 'var(--space-4)', paddingTop: 'var(--space-4)', borderTop: '1px solid var(--color-line)' }}>
          <h3 style={{ fontSize: '14px', fontWeight: 600, color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', margin: '0 0 var(--space-2)' }}>
            Опис набору даних
          </h3>
          <p style={{ margin: 0, fontSize: '15px', lineHeight: 1.6, color: 'var(--color-primary)' }}>
            {card.description || 'Опис набору ще не заповнено.'}
          </p>
        </div>

        {/* Ключові показники (Key Stats) */}
        <div
          className="catalog-card__meta"
          style={{
            gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
            marginTop: 'var(--space-4)',
            marginBottom: 0,
            paddingBottom: 0,
            borderBottom: 'none',
          }}
        >
          <div className="catalog-meta-item">
            <span className="caption">Quality Score</span>
            <div style={{ marginTop: '4px' }}>
              <QualityScore score={card.quality_score} />
            </div>
          </div>
          <div className="catalog-meta-item">
            <span className="caption">Кількість рядків</span>
            <strong>{card.row_count.toLocaleString('uk-UA')}</strong>
          </div>
          <div className="catalog-meta-item">
            <span className="caption">Кількість колонок</span>
            <strong>{card.columns.length}</strong>
          </div>
          <div className="catalog-meta-item">
            <span className="caption">Термін зберігання</span>
            <div style={{ marginTop: '4px' }}>
              <RetentionLabel retentionUntil={card.retention_until} isExpired={isExpired} />
            </div>
          </div>
        </div>
      </div>

      {/* Секція: Словник даних і семантика колонок (UC-12) */}
      <section className="card" style={{ padding: 'var(--space-6)', marginBottom: 'var(--space-6)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginBottom: 'var(--space-4)' }}>
          <IconFileText size={20} style={{ color: 'var(--color-primary)' }} />
          <h2 style={{ fontSize: '18px', fontWeight: 600, margin: 0 }}>
            Словник даних та семантика колонок
          </h2>
        </div>
        <p style={{ fontSize: '13px', color: 'var(--color-text-muted)', margin: '0 0 var(--space-4)' }}>
          Специфікація полів очищеної версії набору даних, їх технічні типи та бізнес-призначення.
        </p>

        <div className="table-wrap">
          <table className="table" style={{ width: '100%' }}>
            <thead>
              <tr>
                <th style={{ width: '22%' }}>Колонка</th>
                <th style={{ width: '15%' }}>Тип даних</th>
                <th style={{ width: '40%' }}>Семантичний опис</th>
                <th style={{ width: '23%' }}>Метод анонімізації</th>
              </tr>
            </thead>
            <tbody>
              {card.columns.map((col) => (
                <tr key={col.name}>
                  <td>
                    <code style={{ fontSize: '13px', color: 'var(--color-primary)', fontWeight: 600 }}>
                      {col.name}
                    </code>
                  </td>
                  <td>
                    <span className="cell-muted" style={{ fontFamily: 'monospace', fontSize: '12px' }}>
                      {col.type}
                    </span>
                  </td>
                  <td>
                    {col.semantics ? (
                      <span style={{ fontSize: '13px', color: 'var(--color-primary)' }}>{col.semantics}</span>
                    ) : (
                      <span className="cell-muted" style={{ fontStyle: 'italic', fontSize: '13px' }}>
                        Семантику не вказано
                      </span>
                    )}
                  </td>
                  <td>
                    {col.method ? (
                      <span className="anonym-tag" style={{ fontSize: '12px', padding: '3px 8px' }}>
                        <code>{col.name}</code>: {col.method}
                      </span>
                    ) : (
                      <span className="cell-muted" style={{ fontSize: '12px' }}>
                        Оригінальне значення
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Дві колонки: Правова підстава та Історія версій */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 'var(--space-6)' }}>
        {/* Секція: Правова підстава */}
        <section className="card" style={{ padding: 'var(--space-6)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginBottom: 'var(--space-3)' }}>
            <IconShield size={20} style={{ color: 'var(--color-primary)' }} />
            <h2 style={{ fontSize: '18px', fontWeight: 600, margin: 0 }}>
              Правова підстава та мета
            </h2>
          </div>
          <p style={{ fontSize: '13px', color: 'var(--color-text-muted)', margin: '0 0 var(--space-4)' }}>
            Правовий режим обробки та цілі використання даних (UC-07 / UC-12).
          </p>

          {card.legal_basis && card.legal_basis.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
              {card.legal_basis.map((lb) => (
                <div
                  key={lb.id}
                  style={{
                    padding: 'var(--space-4)',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--color-line)',
                    background: 'var(--color-light)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 'var(--space-2)' }}>
                    <strong style={{ fontSize: '14px', color: 'var(--color-primary)' }}>
                      {LEGAL_BASIS_TYPE_LABELS[lb.type] ?? lb.type}
                    </strong>
                    <LegalBasisStatusBadge value={lb.status} />
                  </div>
                  <div style={{ fontSize: '13px', color: 'var(--color-neutral)', lineHeight: 1.5 }}>
                    <div>
                      Мета використання:{' '}
                      <span className="purpose-tag" style={{ marginLeft: '4px' }}>
                        {LEGAL_BASIS_PURPOSE_LABELS[lb.purpose] ?? lb.purpose}
                      </span>
                    </div>
                    <div style={{ marginTop: '4px' }}>
                      Дата підстави: <strong>{formatDate(lb.date)}</strong>
                    </div>
                    <div>
                      Діє до: <strong>{lb.valid_until ? formatDate(lb.valid_until) : 'Безстроково'}</strong>
                    </div>
                    {lb.revoked_at && (
                      <div style={{ color: 'var(--color-danger)', marginTop: '4px', fontWeight: 500 }}>
                        Підставу відкликано: {formatDate(lb.revoked_at)}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ padding: 'var(--space-4)', background: 'var(--color-light)', borderRadius: 'var(--radius-md)', textAlign: 'center' }}>
              <p style={{ margin: 0, fontSize: '13px', color: 'var(--color-text-muted)' }}>
                Правову підставу для цього набору ще не зареєстровано.
              </p>
            </div>
          )}

          <div className="compliance-notice" style={{ marginTop: 'var(--space-4)' }}>
            <IconShield size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>
              Згідно з вимогами комплаєнсу (UC-12), реквізити договорів та внутрішні посилання приховані для захисту конфіденційності.
            </span>
          </div>
        </section>

        {/* Секція: Історія версій (Lineage) */}
        <section className="card" style={{ padding: 'var(--space-6)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginBottom: 'var(--space-3)' }}>
            <IconLayers size={20} style={{ color: 'var(--color-primary)' }} />
            <h2 style={{ fontSize: '18px', fontWeight: 600, margin: 0 }}>
              Історія версій (Lineage)
            </h2>
          </div>
          <p style={{ fontSize: '13px', color: 'var(--color-text-muted)', margin: '0 0 var(--space-4)' }}>
            {isConsumer
              ? 'Параметри очищеної версії даних, підготовленої до обміну.'
              : 'Походження даних: оригінал (raw) → очищена версія (clean).'}
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            {card.versions.map((ver, idx) => {
              const isClean = ver.kind === 'clean'
              return (
                <div
                  key={idx}
                  style={{
                    padding: 'var(--space-4)',
                    borderRadius: 'var(--radius-md)',
                    border: `1px solid ${isClean ? 'var(--color-line)' : 'var(--color-line)'}`,
                    background: isClean ? '#f0fdf4' : 'var(--color-light)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 'var(--space-2)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
                      <span
                        className="badge"
                        style={{
                          background: isClean ? 'var(--success-bg)' : 'var(--color-line)',
                          color: isClean ? 'var(--success-text)' : 'var(--color-primary)',
                          fontWeight: 600,
                        }}
                      >
                        {isClean ? 'Очищена версія (clean)' : 'Сирий оригінал (raw)'}
                      </span>
                    </div>
                    <span style={{ fontSize: '12px', color: 'var(--color-text-muted)' }}>
                      {formatDate(ver.created_at)}
                    </span>
                  </div>

                  <div style={{ fontSize: '13px', color: 'var(--color-neutral)' }}>
                    Кількість рядків: <strong>{ver.row_count.toLocaleString('uk-UA')}</strong>
                  </div>

                  {isClean && ver.methods && ver.methods.length > 0 && (
                    <div style={{ marginTop: 'var(--space-2)' }}>
                      <span className="caption" style={{ display: 'block', marginBottom: '4px' }}>
                        Застосовані методи:
                      </span>
                      <div className="anonym-tags">
                        {ver.methods.map((m, mIdx) => (
                          <span key={mIdx} className="anonym-tag">
                            <code>{m.column}</code>: {m.method}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </section>
      </div>

      {/* Модальне вікно запиту на доступ (UC-08) */}
      {requestModalOpen && (
        <div className="modal-backdrop" onClick={closeRequestModal}>
          <div className="modal-dialog" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true">
            <div className="modal-header">
              <h3 className="modal-title">Запит на доступ до набору</h3>
              <button
                type="button"
                className="modal-close"
                onClick={closeRequestModal}
                disabled={requestSubmitting}
                aria-label="Закрити"
              >
                <IconX size={18} />
              </button>
            </div>

            <div className="modal-body">
              {requestSuccess ? (
                <div style={{ textAlign: 'center', padding: 'var(--space-4) 0' }}>
                  <div
                    style={{
                      width: '48px',
                      height: '48px',
                      borderRadius: '50%',
                      background: 'var(--success-bg)',
                      color: 'var(--color-success)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      margin: '0 auto var(--space-3)',
                    }}
                  >
                    <IconCheck size={24} />
                  </div>
                  <h4 style={{ margin: '0 0 var(--space-2)', fontSize: '18px' }}>Запит надіслано</h4>
                  <p style={{ margin: '0 0 var(--space-4)', color: 'var(--color-text-muted)', fontSize: '14px' }}>
                    {requestSuccess}
                  </p>
                  <div style={{ display: 'flex', gap: 'var(--space-3)', justifyContent: 'center' }}>
                    <Button variant="secondary" onClick={closeRequestModal}>
                      Закрити
                    </Button>
                    <Link to="/requests" className="button button--primary">
                      Перейти до «Мої запити»
                    </Link>
                  </div>
                </div>
              ) : (
                <>
                  <p style={{ margin: '0 0 var(--space-4)', fontSize: '14px', color: 'var(--color-neutral)' }}>
                    Ви надсилаєте запит на отримання очищеної версії набору{' '}
                    <strong>«{card.name}»</strong> (клас: {card.data_class}). Власник або Data Steward розгляне ваш запит.
                  </p>

                  {requestError && (
                    <div style={{ marginBottom: 'var(--space-4)' }}>
                      <ErrorMessage title="Помилка надсилання">{requestError}</ErrorMessage>
                    </div>
                  )}

                  <div className="form-group" style={{ marginBottom: 'var(--space-4)' }}>
                    <label htmlFor="card-req-purpose" className="form-label" style={{ fontWeight: 600, display: 'block', marginBottom: 'var(--space-1)' }}>
                      Цільове призначення використання (Purpose) *
                    </label>
                    <select
                      id="card-req-purpose"
                      className="form-select"
                      value={selectedPurpose}
                      onChange={(e) => setSelectedPurpose(e.target.value as LegalBasisPurpose)}
                      disabled={requestSubmitting}
                      style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--color-line)' }}
                    >
                      {PURPOSES.map((p) => (
                        <option key={p} value={p}>
                          {LEGAL_BASIS_PURPOSE_LABELS[p]}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="form-group" style={{ marginBottom: 'var(--space-4)' }}>
                    <label htmlFor="card-req-details" className="form-label" style={{ fontWeight: 600, display: 'block', marginBottom: 'var(--space-1)' }}>
                      Обґрунтування запиту (мінімум 10 символів) *
                    </label>
                    <textarea
                      id="card-req-details"
                      className="form-textarea"
                      rows={3}
                      placeholder="Опишіть проект, аналітичне завдання або звіт, для якого потрібні ці дані..."
                      value={purposeDetails}
                      onChange={(e) => setPurposeDetails(e.target.value)}
                      disabled={requestSubmitting}
                      style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--color-line)', fontSize: '14px' }}
                    />
                  </div>

                  <div className="compliance-notice" style={{ marginBottom: 'var(--space-4)' }}>
                    <IconAlert size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                    <span>
                      Згідно з GDPR та регламентом DCR, доступ надається виключно для вказаної мети. Використання для інших цілей заборонено.
                    </span>
                  </div>

                  <div className="modal-footer" style={{ display: 'flex', justifyContent: 'flex-end', gap: 'var(--space-2)' }}>
                    <Button variant="secondary" onClick={closeRequestModal} disabled={requestSubmitting}>
                      Скасувати
                    </Button>
                    <Button
                      variant="primary"
                      onClick={handleSendRequest}
                      disabled={requestSubmitting || purposeDetails.trim().length < 10}
                    >
                      {requestSubmitting ? 'Надсилання...' : 'Надіслати запит'}
                    </Button>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
      {/* Модальне вікно дострокового видалення Data Steward'ом (UC-13) */}
      {expireModalOpen && (
        <ExpireDatasetModal
          datasetId={card.id}
          datasetName={card.name}
          onClose={() => setExpireModalOpen(false)}
          onExpired={handleExpired}
          onAlreadyExpired={() => {
            setCard((prev) =>
              prev ? { ...prev, status: 'expired', expired_at: new Date().toISOString() } : prev,
            )
          }}
        />
      )}
    </div>
  )
}
