import axios from 'axios'
import type { VideoAsset } from '@hw/shared/types'
import { ensureCsrf } from './client'

const uploadClient = axios.create({
  baseURL: '/api/v1',
  withCredentials: true,
  timeout: 180000
})

uploadClient.interceptors.request.use(async (config) => {
  const token = await ensureCsrf()
  config.headers = config.headers || {}
  config.headers['X-CSRF-Token'] = token
  return config
})

export interface UploadStatus {
  id: string
  size: number
  chunk_size: number
  received: number[]
  expires_at: string
  completed?: boolean
  asset?: VideoAsset
}

export async function startAssetUpload(size: number): Promise<UploadStatus> {
  const { data } = await uploadClient.post<UploadStatus>('/admin/asset-uploads', { size })
  return data
}

export async function getAssetUpload(uploadId: string): Promise<UploadStatus> {
  const { data } = await uploadClient.get<UploadStatus>(`/admin/asset-uploads/${uploadId}`)
  return data
}

export async function putAssetChunk(
  uploadId: string,
  index: number,
  chunk: Blob
): Promise<{ id: string; received: number[] }> {
  const { data } = await uploadClient.put<{ id: string; received: number[] }>(
    `/admin/asset-uploads/${uploadId}/chunks/${index}`,
    chunk,
    { headers: { 'Content-Type': 'application/octet-stream' } }
  )
  return data
}

export async function completeAssetUpload(uploadId: string): Promise<VideoAsset> {
  const { data } = await uploadClient.post<VideoAsset>(`/admin/asset-uploads/${uploadId}/complete`)
  return data
}

export async function cancelAssetUpload(uploadId: string): Promise<void> {
  await uploadClient.delete(`/admin/asset-uploads/${uploadId}`)
}

export async function uploadAssetInChunks(
  file: File,
  onProgress: (percent: number) => void,
  signal?: { cancelled: boolean }
): Promise<VideoAsset> {
  const start = await startAssetUpload(file.size)
  const chunkSize = start.chunk_size
  const total = Math.ceil(file.size / chunkSize)
  for (let index = 0; index < total; index += 1) {
    if (signal?.cancelled) {
      await cancelAssetUpload(start.id)
      throw new Error('上传已取消')
    }
    const from = index * chunkSize
    const chunk = file.slice(from, Math.min(from + chunkSize, file.size))
    await putAssetChunk(start.id, index, chunk)
    onProgress(Math.round(((index + 1) / total) * 96))
  }
  onProgress(98)
  const asset = await completeAssetUpload(start.id)
  onProgress(100)
  return asset
}
