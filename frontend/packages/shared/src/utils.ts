import type { ApiErrorBody } from './types'

export function formatMoney(cents: number | null | undefined): string {
  const value = Number(cents ?? 0)
  return `¥${(value / 100).toFixed(2)}`
}

export function yuanToCents(input: string | number): number {
  const value = typeof input === 'number' ? input : Number(String(input).trim())
  if (!Number.isFinite(value) || value < 0) return 0
  return Math.round(value * 100)
}

export function centsToYuan(cents: number): string {
  return (Number(cents || 0) / 100).toFixed(2)
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatDate(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatDuration(seconds: number | null | undefined): string {
  const total = Math.max(0, Math.round(Number(seconds || 0)))
  if (!total) return '待更新'
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  if (h > 0) return `${h} 小时 ${m} 分`
  if (m > 0) return `${m} 分 ${s} 秒`
  return `${s} 秒`
}

export function formatFileSize(bytes: number | null | undefined): string {
  const value = Number(bytes || 0)
  if (value >= 1024 * 1024 * 1024) return `${(value / 1024 / 1024 / 1024).toFixed(2)} GiB`
  if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MiB`
  if (value >= 1024) return `${(value / 1024).toFixed(0)} KiB`
  return `${value} B`
}

export function progressPercent(position: number, duration: number): number {
  if (!duration) return 0
  return Math.min(100, Math.max(0, Math.round((position / duration) * 100)))
}

export function errorMessage(error: unknown, fallback = '操作失败，请稍后重试'): string {
  if (!error) return fallback
  if (typeof error === 'string') return error
  const maybe = error as { response?: { data?: ApiErrorBody }; message?: string; code?: string }
  const body = maybe.response?.data
  if (body?.message) {
    return body.request_id ? `${body.message}（请求编号 ${body.request_id.slice(0, 8)}）` : body.message
  }
  return maybe.message || fallback
}

export function errorCode(error: unknown): string {
  const maybe = error as { response?: { data?: ApiErrorBody }; code?: string }
  return maybe.response?.data?.code || maybe.code || ''
}

export function isUnauthorized(error: unknown): boolean {
  const maybe = error as { response?: { status?: number } }
  return maybe.response?.status === 401
}

export function buildQuery(params: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, String(value))
  })
  const query = search.toString()
  return query ? `?${query}` : ''
}

export function courseInitial(title: string): string {
  return (title || '课').trim().slice(0, 1).toUpperCase()
}

export function relativeTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value).getTime()
  if (Number.isNaN(date)) return '—'
  const diff = Date.now() - date
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  if (diff < 7 * 86_400_000) return `${Math.floor(diff / 86_400_000)} 天前`
  return formatDate(value)
}

export function hasAnyRole(roles: string[], allowed: string[]): boolean {
  if (roles.includes('superadmin')) return true
  return roles.some((role) => allowed.includes(role))
}
