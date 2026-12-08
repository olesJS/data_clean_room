import { config } from '../config'
import { request } from './client'

export interface AuditEvent {
  id: number
  timestamp: string
  actor: string
  action: string
  object: string
  result: string
}

const MOCK_EVENTS: AuditEvent[] = [
  { id: 6, timestamp: '2026-12-05T14:32:10Z', actor: 'consumer@example.com', action: 'DOWNLOAD', object: 'request:12', result: 'SUCCESS' },
  { id: 5, timestamp: '2026-12-05T14:20:41Z', actor: 'steward@example.com', action: 'REQUEST_APPROVED', object: 'request:12', result: 'SUCCESS' },
  { id: 4, timestamp: '2026-12-05T13:58:02Z', actor: 'consumer@example.com', action: 'REQUEST', object: 'dataset:3', result: 'SUCCESS' },
  { id: 3, timestamp: '2026-12-05T12:10:33Z', actor: 'consumer@example.com', action: 'DOWNLOAD', object: 'request:9', result: 'CONFLICT' },
  { id: 2, timestamp: '2026-12-04T16:45:00Z', actor: 'provider@example.com', action: 'PUBLISH', object: 'dataset:3', result: 'SUCCESS' },
  { id: 1, timestamp: '2026-12-04T16:30:12Z', actor: 'provider@example.com', action: 'UPLOAD_DATASET', object: 'dataset:3', result: 'FORBIDDEN' },
]

/** Бекенд зберігає час в UTC, але віддає його без позначки зони. */
export function parseAuditTime(iso: string): Date {
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`)
}

/**
 * Журнал аудиту (UC-11). Увесь журнал бекенд повертає від нових подій до старих,
 * ланцюг одного набору (dataset_id) — від старих до нових.
 */
export async function getAuditLogs(datasetId?: number): Promise<AuditEvent[]> {
  if (config.useMock) {
    return datasetId ? MOCK_EVENTS.filter((e) => e.object === `dataset:${datasetId}`) : MOCK_EVENTS
  }
  const qs = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : ''
  return request<AuditEvent[]>(`/api/audit${qs}`)
}

const CSV_HEADER = ['timestamp', 'actor', 'action', 'object', 'result'] as const

function csvCell(value: string): string {
  // Назву файлу задає користувач: апостроф не дає Excel виконати її як формулу
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value
  return /[",\r\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe
}

/** CSV з BOM, щоб Excel коректно читав UTF-8. */
export function auditToCsv(events: AuditEvent[]): string {
  const lines = events.map((e) => CSV_HEADER.map((k) => csvCell(String(e[k] ?? ''))).join(','))
  return '﻿' + [CSV_HEADER.join(','), ...lines].join('\r\n')
}

export function downloadAuditCsv(events: AuditEvent[]) {
  const blob = new Blob([auditToCsv(events)], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `audit_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
