import { config, endpoints } from '../config'
import { ApiError, NETWORK_ERROR, extractError, notifyUnauthorized, request } from './client'
import {
  mockDatasetProfile,
  mockDatasets,
  mockExpireDataset,
  mockPiiScan,
  mockPiiUpdate,
  mockUpdateDatasetMetadata,
  mockUpload,
} from './mock'
import { storage } from '../auth/storage'
import type {
  ColumnDataType,
  DatasetMetadataResponse,
  DatasetMetadataUpdate,
  DatasetProfileResponse,
  DatasetVersion,
  ExpireResult,
  PiiFinding,
  PiiScanResponse,
  PiiUpdatePayload,
  UploadResult,
  VersionStatus,
} from './types'

function normalizeVersionStatus(raw: unknown): VersionStatus {
  const s = String(raw ?? 'uploaded').trim().toLowerCase()
  if (s === 'published') return 'Published'
  if (s === 'expired') return 'Expired'
  if (s === 'needs attention' || s === 'needs_attention') return 'Needs attention'
  if (s === 'profiled') return 'Profiled'
  return 'Uploaded'
}

/** GET /datasets. Мапимо бекенд-відповідь на інтерфейс фронтенду DatasetVersion */
export async function fetchDatasets(): Promise<DatasetVersion[]> {
  if (config.useMock) return mockDatasets()
  const rawList = await request<Record<string, unknown>[]>(endpoints.datasets)

  return rawList.map((item) => ({
    id: Number(item.id),
    dataset_id: Number(item.id),
    dataset_name: (item.name as string) || '',
    file_name: (item.original_filename as string) || (item.name as string) || '',
    format: ((item.file_type as string) || 'CSV').toUpperCase() as 'CSV' | 'JSON',
    data_class: ((item.data_class as string) || 'Internal') as DatasetVersion['data_class'],
    status: normalizeVersionStatus(item.status),
    quality_score: (item.quality_score as number | null) ?? null,
    version_number: 1,
    parent_version_id: null,
    updated_at: (item.created_at as string) || new Date().toISOString(),
    retention_until: (item.retention_until as string | null) ?? null,
    published_at: (item.published_at as string | null) ?? null,
    expired_at: (item.expired_at as string | null) ?? null,
    expired_by: (item.expired_by as string | null) ?? null,
    uploaded_by: (item.uploaded_by as string | undefined) ?? undefined,
    columns: (item.columns as Record<string, string> | undefined) ?? undefined,
    description: (item.description as string | null) ?? null,
    column_semantics: (item.column_semantics as Record<string, string> | null) ?? null,
  }))
}

/** PATCH /api/datasets/:id/metadata — збереження опису набору та семантики колонок (UC-12, SCRUM-85). */
export function updateDatasetMetadata(
  datasetId: number | string,
  payload: DatasetMetadataUpdate,
): Promise<DatasetMetadataResponse> {
  if (config.useMock) return mockUpdateDatasetMetadata(datasetId, payload)
  return request<DatasetMetadataResponse>(endpoints.datasetMetadata(datasetId), {
    method: 'PATCH',
    body: payload,
  })
}

/** POST /api/datasets/:id/expire — дострокове видалення набору Data Steward'ом (UC-13). */
export function expireDataset(datasetId: number | string): Promise<ExpireResult> {
  if (config.useMock) return mockExpireDataset(datasetId)
  return request<ExpireResult>(endpoints.datasetExpire(datasetId), {
    method: 'POST',
    body: {},
  })
}

/** Бекенд віддає типи pandas (int64, float64, str, bool, datetime64…), UI працює з чотирма групами. */
export function toColumnDataType(raw: string): ColumnDataType {
  const t = raw.toLowerCase()
  if (t === 'numeric' || /^u?int|^float/.test(t)) return 'numeric'
  if (t.startsWith('bool')) return 'boolean'
  if (t.startsWith('datetime')) return 'datetime'
  return 'string'
}

/** GET /api/datasets/:id/profile. Отримання результатів профілювання та Quality Score. */
export function fetchDatasetProfile(id: number | string): Promise<DatasetProfileResponse> {
  if (config.useMock) return mockDatasetProfile(id)
  return request<DatasetProfileResponse>(endpoints.datasetProfile(id))
}

/** GET /api/datasets/:id/pii — результати PII-сканування. */
export function fetchPiiScan(id: number | string): Promise<PiiScanResponse> {
  if (config.useMock) return mockPiiScan(id)
  return request<PiiScanResponse>(endpoints.datasetPii(id))
}

/** PATCH /api/datasets/:id/pii/:col — підтвердити або виправити PII-класифікацію колонки. */
export function updatePiiColumn(
  id: number | string,
  columnName: string,
  payload: PiiUpdatePayload
): Promise<PiiFinding> {
  if (config.useMock) return mockPiiUpdate(id, columnName, payload)
  return request<PiiFinding>(endpoints.datasetPiiColumn(id, columnName), {
    method: 'PATCH',
    body: payload,
  })
}

interface UploadParams {
  name: string
  file: File
  /** Якщо задано, файл стає новою версією цього набору. */
  datasetId?: number
  onProgress: (percent: number) => void
}

/**
 * POST /datasets (multipart/form-data: поля `name`, `file` і необов’язкове `dataset_id`).
 * XMLHttpRequest потрібен, бо fetch не показує прогрес відправки.
 * Назви полів треба підтвердити з D.
 */
export function uploadDataset({ name, file, datasetId, onProgress }: UploadParams): Promise<UploadResult> {
  if (config.useMock) return mockUpload(onProgress)

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', config.apiUrl + endpoints.datasets)
    const token = storage.getToken()
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100))
    }
    xhr.onerror = () => reject(new ApiError(NETWORK_ERROR, 0))
    xhr.onload = () => {
      let data: unknown = null
      try { data = JSON.parse(xhr.responseText) } catch { /* відповідь без JSON */ }
      if (xhr.status === 401) notifyUnauthorized()
      if (xhr.status >= 200 && xhr.status < 300) resolve((data ?? {}) as UploadResult)
      else reject(new ApiError(extractError(data, `Помилка сервера (${xhr.status})`), xhr.status))
    }

    const form = new FormData()
    form.append('name', name)
    form.append('file', file)
    if (datasetId !== undefined) form.append('dataset_id', String(datasetId))
    xhr.send(form)
  })
}
