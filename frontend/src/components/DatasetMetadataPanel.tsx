// frontend/src/components/DatasetMetadataPanel.tsx
// Панель введення опису набору та семантики колонок на екрані публікації (UC-12, SCRUM-85).

import { useEffect, useMemo, useState } from 'react'
import { ApiError } from '../api/client'
import { fetchDatasetProfile, updateDatasetMetadata } from '../api/datasets'
import type { DatasetMetadataResponse, DatasetVersion } from '../api/types'
import { useAuth } from '../auth/useAuth'
import { Button } from './Button'
import { ErrorMessage } from './ErrorMessage'
import { IconCheck, IconFileText, IconInfo } from './icons'

const DESCRIPTION_MAX_LEN = 2000
const SEMANTICS_MAX_LEN = 300

/** Підказки семантики колонок з розділу 2 docs/governance/data-dictionary.md. */
const DATA_DICTIONARY_SUGGESTIONS: Record<string, string> = {
  employee_id: 'Табельний номер працівника',
  full_name: 'ПІБ працівника',
  ipn: 'Реєстраційний номер облікової картки платника податків',
  iban: 'Рахунок отримувача виплати',
  position: 'Посада',
  department: 'Підрозділ',
  amount_uah: 'Сума виплати, грн',
  payment_date: 'Дата виплати',
  customer_id: 'Внутрішній ідентифікатор клієнта',
  email: 'Електронна пошта',
  phone: 'Телефон',
  birth_date: 'Дата народження',
  age: 'Повний вік',
  city: 'Місто проживання',
  registration_date: 'Дата реєстрації клієнта',
}

function getSuggestedDescription(datasetName: string): string {
  const lower = datasetName.toLowerCase()
  if (lower.includes('payroll')) {
    return 'Виплати працівникам за 2026 р. для зовнішнього аудиту'
  }
  if (lower.includes('customer')) {
    return 'Реєстр клієнтів із маскованими контактами для маркетингової аналітики'
  }
  return ''
}

function getSuggestedColumnSemantics(colName: string, datasetName: string): string | undefined {
  if (colName === 'full_name' && datasetName.toLowerCase().includes('customer')) {
    return 'Імʼя та прізвище клієнта'
  }
  return DATA_DICTIONARY_SUGGESTIONS[colName]
}

interface DatasetMetadataPanelProps {
  datasetId: number | string
  dataset: DatasetVersion | null
  isExpired?: boolean
  onSaved?: (res: DatasetMetadataResponse) => void
}

export function DatasetMetadataPanel({
  datasetId,
  dataset,
  isExpired = false,
  onSaved,
}: DatasetMetadataPanelProps) {
  const { role, email } = useAuth()
  const isOwner =
    role === 'DataProvider' &&
    (!dataset?.uploaded_by || !email || dataset.uploaded_by === email)
  const canEdit = isOwner && !isExpired

  const [columnsMap, setColumnsMap] = useState<Record<string, string>>({})
  const [description, setDescription] = useState('')
  const [semantics, setSemantics] = useState<Record<string, string>>({})
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  // Ініціалізуємо поточні значення з GET /api/datasets або (fallback) з профілю
  useEffect(() => {
    if (!dataset) return
    setDescription(dataset.description ?? '')
    setSemantics(dataset.column_semantics ?? {})
    setDirty(false)

    if (dataset.columns && Object.keys(dataset.columns).length > 0) {
      setColumnsMap(dataset.columns)
      return
    }

    let cancelled = false
    fetchDatasetProfile(datasetId)
      .then((profile) => {
        if (cancelled) return
        const mapped: Record<string, string> = {}
        for (const col of profile.columns) {
          mapped[col.name] = col.type
        }
        setColumnsMap(mapped)
      })
      .catch(() => {
        // Якщо профіль ще недоступний, таблиця колонок залишиться порожньою
      })
    return () => {
      cancelled = true
    }
  }, [dataset, datasetId])

  const columnEntries = useMemo(() => Object.entries(columnsMap), [columnsMap])
  const datasetLabel = dataset?.dataset_name || dataset?.file_name || ''

  const hasSuggestionsAvailable = useMemo(() => {
    const descSuggestion = !description.trim() && Boolean(getSuggestedDescription(datasetLabel))
    const colSuggestion = columnEntries.some(([col]) => {
      const hasVal = Boolean((semantics[col] ?? '').trim())
      return !hasVal && Boolean(getSuggestedColumnSemantics(col, datasetLabel))
    })
    return descSuggestion || colSuggestion
  }, [columnEntries, datasetLabel, description, semantics])

  const applyDictionarySuggestions = () => {
    if (!canEdit) return
    let changed = false

    if (!description.trim()) {
      const suggestedDesc = getSuggestedDescription(datasetLabel)
      if (suggestedDesc) {
        setDescription(suggestedDesc)
        changed = true
      }
    }

    const nextSemantics = { ...semantics }
    for (const [col] of columnEntries) {
      if (!(nextSemantics[col] ?? '').trim()) {
        const hint = getSuggestedColumnSemantics(col, datasetLabel)
        if (hint) {
          nextSemantics[col] = hint
          changed = true
        }
      }
    }
    if (changed) {
      setSemantics(nextSemantics)
      setDirty(true)
      setNotice(null)
      setError(null)
    }
  }

  const handleSave = async () => {
    if (!canEdit) return
    setSaving(true)
    setError(null)
    setNotice(null)

    const trimmedDescription = description.trim()
    if (trimmedDescription.length > DESCRIPTION_MAX_LEN) {
      setError(`Опис набору не може перевищувати ${DESCRIPTION_MAX_LEN} символів.`)
      setSaving(false)
      return
    }

    const cleanedSemantics: Record<string, string> = {}
    for (const [col] of columnEntries) {
      const val = (semantics[col] ?? '').trim()
      if (val.length > SEMANTICS_MAX_LEN) {
        setError(`Семантика колонки «${col}» не може перевищувати ${SEMANTICS_MAX_LEN} символів.`)
        setSaving(false)
        return
      }
      if (val.length > 0) {
        cleanedSemantics[col] = val
      }
    }

    try {
      const res = await updateDatasetMetadata(datasetId, {
        description: trimmedDescription || null,
        column_semantics: Object.keys(cleanedSemantics).length > 0 ? cleanedSemantics : null,
      })
      setDescription(res.description ?? '')
      setSemantics(res.column_semantics ?? {})
      setDirty(false)
      setNotice('Опис набору та семантику колонок збережено.')
      onSaved?.(res)
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 403) {
          setError('Немає прав: редагувати опис і семантику може лише власник набору (Data Provider).')
        } else if (err.status === 409) {
          setError('Набір видалено після терміну зберігання — редагування метаданих неможливе.')
        } else {
          setError(err.message)
        }
      } else {
        setError(err instanceof Error ? err.message : 'Не вдалося зберегти метадані набору')
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="card" aria-labelledby="metadata-title">
      <div className="page-header page-header--row">
        <div>
          <h2 id="metadata-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <IconFileText size={20} />
            <span>Опис набору та семантика колонок (UC-12)</span>
          </h2>
          <p className="subtitle">
            Ці поля відображатимуться на картці набору в Каталозі. Заповнюються власником набору (Data Provider).
          </p>
        </div>

        {canEdit && hasSuggestionsAvailable && (
          <Button
            variant="secondary"
            onClick={applyDictionarySuggestions}
            disabled={saving}
            title="Підставити типові значення з розділу 2 словника даних"
          >
            Підставити зі словника даних
          </Button>
        )}
      </div>

      {!isOwner && (
        <div className="alert alert--info" style={{ marginTop: 'var(--space-3)' }}>
          <IconInfo size={16} />
          <div className="alert__body">
            <span>Редагувати опис і семантику може лише власник набору (Data Provider).</span>
          </div>
        </div>
      )}

      {error && (
        <div style={{ marginTop: 'var(--space-3)' }}>
          <ErrorMessage title="Помилка збереження метаданих">{error}</ErrorMessage>
        </div>
      )}

      {notice && (
        <div className="alert alert--success" style={{ marginTop: 'var(--space-3)' }}>
          <IconCheck size={16} />
          <div className="alert__body">
            <span>{notice}</span>
          </div>
        </div>
      )}

      {/* Поле опису набору */}
      <div className="form-group" style={{ marginTop: 'var(--space-4)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '4px' }}>
          <label htmlFor="dataset-description" className="form-label" style={{ fontWeight: 600, margin: 0 }}>
            Опис набору
          </label>
          <span className="caption text-muted">
            {description.length} / {DESCRIPTION_MAX_LEN}
          </span>
        </div>
        <textarea
          id="dataset-description"
          className="form-textarea"
          rows={3}
          maxLength={DESCRIPTION_MAX_LEN}
          placeholder="Опишіть зміст, призначення набору та період, за який зібрано дані..."
          value={description}
          onChange={(e) => {
            setDescription(e.target.value)
            setDirty(true)
            setNotice(null)
          }}
          disabled={!canEdit || saving}
          style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--color-line)', fontSize: '14px' }}
        />
      </div>

      {/* Таблиця колонок із семантикою */}
      <div style={{ marginTop: 'var(--space-4)' }}>
        <h3 style={{ fontSize: '14px', fontWeight: 600, margin: '0 0 var(--space-2)' }}>
          Семантика колонок ({columnEntries.length})
        </h3>

        {columnEntries.length === 0 ? (
          <p className="cell-muted" style={{ fontSize: '13px' }}>
            Список колонок набору ще завантажується або недоступний.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="table" style={{ width: '100%' }}>
              <thead>
                <tr>
                  <th style={{ width: '24%' }}>Колонка</th>
                  <th style={{ width: '16%' }}>Тип</th>
                  <th style={{ width: '60%' }}>Семантика (опис значення, до {SEMANTICS_MAX_LEN} симв.)</th>
                </tr>
              </thead>
              <tbody>
                {columnEntries.map(([colName, colType]) => {
                  const val = semantics[colName] ?? ''
                  const placeholder =
                    getSuggestedColumnSemantics(colName, datasetLabel) ??
                    'Вкажіть бізнес-призначення колонки...'
                  return (
                    <tr key={colName}>
                      <td>
                        <code style={{ fontSize: '13px', fontWeight: 600, color: 'var(--color-primary)' }}>
                          {colName}
                        </code>
                      </td>
                      <td>
                        <span className="cell-muted" style={{ fontFamily: 'monospace', fontSize: '12px' }}>
                          {colType}
                        </span>
                      </td>
                      <td>
                        <input
                          type="text"
                          className="form-input"
                          maxLength={SEMANTICS_MAX_LEN}
                          placeholder={placeholder}
                          value={val}
                          onChange={(e) => {
                            setSemantics((prev) => ({
                              ...prev,
                              [colName]: e.target.value,
                            }))
                            setDirty(true)
                            setNotice(null)
                          }}
                          disabled={!canEdit || saving}
                          aria-label={`Семантика колонки ${colName}`}
                          style={{ width: '100%' }}
                        />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {canEdit && (
        <div
          className="card__footer"
          style={{
            marginTop: 'var(--space-4)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 'var(--space-3)',
          }}
        >
          <span className="caption text-muted">
            {dirty ? 'Є незбережені зміни' : 'Зміни збережено або не вносились'}
          </span>
          <Button variant="primary" onClick={handleSave} disabled={saving}>
            {saving ? 'Збереження…' : 'Зберегти опис і семантику'}
          </Button>
        </div>
      )}
    </section>
  )
}
