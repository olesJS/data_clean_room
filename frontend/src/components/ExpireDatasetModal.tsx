// frontend/src/components/ExpireDatasetModal.tsx
// Модальне вікно підтвердження дострокового видалення набору Data Steward'ом (UC-13, SCRUM-86).

import { useState } from 'react'
import { ApiError } from '../api/client'
import { expireDataset } from '../api/datasets'
import type { ExpireResult } from '../api/types'
import { Button } from './Button'
import { ErrorMessage } from './ErrorMessage'
import { IconAlert, IconTrash, IconX } from './icons'

interface ExpireDatasetModalProps {
  datasetId: number
  datasetName: string
  onClose: () => void
  onExpired: (result: ExpireResult) => void
  /** Викликається, якщо сервер повернув 409 «Dataset is already expired», щоб UI синхронізував статус. */
  onAlreadyExpired?: (datasetId: number) => void
}

function formatExpireError(err: unknown): { message: string; alreadyExpired: boolean } {
  if (err instanceof ApiError) {
    const raw = err.message.toLowerCase()
    if (err.status === 403) {
      return {
        message: 'Немає прав: дострокове видалення дозволено лише ролі Data Steward.',
        alreadyExpired: false,
      }
    }
    if (err.status === 404) {
      return {
        message: 'Набір даних не знайдено на сервері.',
        alreadyExpired: false,
      }
    }
    if (err.status === 409) {
      if (raw.includes('already expired')) {
        return {
          message: 'Цей набір уже видалено після терміну зберігання.',
          alreadyExpired: true,
        }
      }
      if (raw.includes('only published')) {
        return {
          message: 'Достроково видалити можна лише опублікований набір даних.',
          alreadyExpired: false,
        }
      }
      return {
        message: err.message || 'Неможливо видалити набір у поточному стані (409).',
        alreadyExpired: false,
      }
    }
    return { message: err.message, alreadyExpired: false }
  }
  return {
    message: err instanceof Error ? err.message : 'Не вдалося виконати дострокове видалення.',
    alreadyExpired: false,
  }
}

export function ExpireDatasetModal({
  datasetId,
  datasetName,
  onClose,
  onExpired,
  onAlreadyExpired,
}: ExpireDatasetModalProps) {
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleConfirm = async () => {
    setSubmitting(true)
    setError(null)
    try {
      const result = await expireDataset(datasetId)
      onExpired(result)
    } catch (err) {
      const parsed = formatExpireError(err)
      setError(parsed.message)
      if (parsed.alreadyExpired && onAlreadyExpired) {
        onAlreadyExpired(datasetId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={() => !submitting && onClose()}>
      <div
        className="modal-dialog"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="expire-modal-title"
      >
        <div className="modal-header">
          <h3 id="expire-modal-title" className="modal-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <IconTrash size={18} style={{ color: 'var(--color-danger)' }} />
            <span>Дострокове видалення набору</span>
          </h3>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            disabled={submitting}
            aria-label="Закрити"
          >
            <IconX size={18} />
          </button>
        </div>

        <div className="modal-body">
          <p style={{ margin: '0 0 var(--space-3)', fontSize: '14px' }}>
            Ви збираєтеся достроково завершити термін зберігання набору{' '}
            <strong>«{datasetName}»</strong> (ID: {datasetId}).
          </p>

          <div className="alert-banner alert-banner--danger" style={{ marginBottom: 'var(--space-4)' }}>
            <IconAlert size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div style={{ fontSize: '13px', lineHeight: 1.5 }}>
              <strong>Увага: дія є незворотною!</strong>
              <ul style={{ margin: '6px 0 0', paddingLeft: '18px' }}>
                <li>Файли сирої (<code>raw</code>) та очищеної (<code>clean</code>) версій буде видалено безповоротно.</li>
                <li>Метадані набору, структура колонок, правові підстави та журнал аудиту залишаться в системі.</li>
                <li>Усі відкриті та схвалені запити на доступ перейдуть у статус <strong>«Видалено»</strong>.</li>
              </ul>
            </div>
          </div>

          {error && (
            <div style={{ marginBottom: 'var(--space-4)' }}>
              <ErrorMessage title="Не вдалося видалити набір">{error}</ErrorMessage>
            </div>
          )}

          <div className="modal-footer" style={{ display: 'flex', justifyContent: 'flex-end', gap: 'var(--space-2)' }}>
            <Button variant="secondary" onClick={onClose} disabled={submitting}>
              Скасувати
            </Button>
            <Button
              variant="primary"
              onClick={handleConfirm}
              disabled={submitting}
              style={{ background: 'var(--color-danger)', borderColor: 'var(--color-danger)', color: '#fff' }}
            >
              <IconTrash size={14} />
              <span>{submitting ? 'Видалення…' : 'Видалити зараз'}</span>
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
