import type {
  AuditLog,
  Course,
  DashboardData,
  Entitlement,
  Lesson,
  Mapping,
  Order,
  OrderItem,
  PageResult,
  RedeemCode,
  Shop,
  User,
  VideoAsset
} from '@hw/shared/types'
import { client } from './client'

export async function fetchDashboard(): Promise<DashboardData> {
  const { data } = await client.get<DashboardData>('/admin/dashboard')
  return data
}

export async function fetchAdminCourses(params: { p?: number; q?: string } = {}): Promise<PageResult<Course>> {
  const { data } = await client.get<PageResult<Course>>('/admin/courses', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function createCourse(payload: {
  code: string
  title: string
  description?: string
  cover?: string
}): Promise<Course> {
  const { data } = await client.post<Course>('/admin/courses', payload)
  return data
}

export async function updateCourse(
  courseId: string,
  payload: Partial<Pick<Course, 'title' | 'description' | 'cover' | 'status'>>
): Promise<Course> {
  const { data } = await client.patch<Course>(`/admin/courses/${courseId}`, payload)
  return data
}

export async function fetchLessons(courseId: string): Promise<{ items: Lesson[] }> {
  const { data } = await client.get<{ items: Lesson[] }>(`/admin/courses/${courseId}/lessons`)
  return data
}

export async function createLesson(
  courseId: string,
  payload: { title: string; sort_order: number; asset_id?: string | null; duration?: number }
): Promise<Lesson> {
  const { data } = await client.post<Lesson>(`/admin/courses/${courseId}/lessons`, payload)
  return data
}

export async function updateLesson(
  lessonId: string,
  payload: Partial<Pick<Lesson, 'title' | 'sort_order' | 'asset_id' | 'duration' | 'status'>>
): Promise<Lesson> {
  const { data } = await client.patch<Lesson>(`/admin/lessons/${lessonId}`, payload)
  return data
}

export async function fetchAssets(params: { p?: number } = {}): Promise<PageResult<VideoAsset>> {
  const { data } = await client.get<PageResult<VideoAsset>>('/admin/assets', {
    params: { p: params.p || 1 }
  })
  return data
}

export async function deleteAsset(assetId: string, reason: string): Promise<void> {
  await client.delete(`/admin/assets/${assetId}`, { data: { reason } })
}

export function assetSourceUrl(assetId: string): string {
  return `/api/v1/admin/assets/${assetId}/source`
}

export async function fetchShops(params: { p?: number } = {}): Promise<PageResult<Shop>> {
  const { data } = await client.get<PageResult<Shop>>('/admin/shops', {
    params: { p: params.p || 1 }
  })
  return data
}

export async function createShop(payload: {
  channel: string
  external_shop_id: string
}): Promise<Shop> {
  const { data } = await client.post<Shop>('/admin/shops', payload)
  return data
}

export async function fetchMappings(params: { p?: number } = {}): Promise<PageResult<Mapping>> {
  const { data } = await client.get<PageResult<Mapping>>('/admin/product-mappings', {
    params: { p: params.p || 1 }
  })
  return data
}

export async function createMapping(payload: {
  shop_id: string
  external_sku: string
  course_id: string
}): Promise<Mapping> {
  const { data } = await client.post<Mapping>('/admin/product-mappings', payload)
  return data
}

export async function updateMapping(
  mappingId: string,
  payload: { course_id?: string; status?: string }
): Promise<Mapping> {
  const { data } = await client.patch<Mapping>(`/admin/product-mappings/${mappingId}`, payload)
  return data
}

export async function fetchOrders(params: { p?: number; q?: string } = {}): Promise<PageResult<Order>> {
  const { data } = await client.get<PageResult<Order>>('/admin/orders', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function createOrder(payload: {
  shop_id: string
  external_order_id: string
  source: 'manual' | 'demo'
  items: Array<{ external_line_id: string; sku: string; quantity: 1; amount: number }>
}): Promise<Order> {
  const { data } = await client.post<Order>('/admin/orders', payload)
  return data
}

export async function verifyPayment(itemId: string, reason: string): Promise<OrderItem> {
  const { data } = await client.post<OrderItem>(`/admin/order-items/${itemId}/verify-payment`, {
    reason
  })
  return data
}

export async function issueCode(itemId: string, days: number): Promise<RedeemCode> {
  const { data } = await client.post<RedeemCode>(`/admin/order-items/${itemId}/redeem-codes`, {
    days
  })
  return data
}

export async function refundOrderItem(
  itemId: string,
  payload: { external_refund_id: string; reason: string }
): Promise<unknown> {
  const { data } = await client.post(`/admin/order-items/${itemId}/refunds`, payload)
  return data
}

export async function fetchCodes(params: { p?: number; q?: string } = {}): Promise<PageResult<RedeemCode>> {
  const { data } = await client.get<PageResult<RedeemCode>>('/admin/redeem-codes', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function voidCode(codeId: string, reason: string): Promise<void> {
  await client.post(`/admin/redeem-codes/${codeId}/void`, { reason })
}

export async function fetchEntitlements(params: {
  p?: number
  q?: string
} = {}): Promise<PageResult<Entitlement>> {
  const { data } = await client.get<PageResult<Entitlement>>('/admin/entitlements', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function revokeEntitlement(entitlementId: string, reason: string): Promise<void> {
  await client.post(`/admin/entitlements/${entitlementId}/revoke`, { reason })
}

export async function fetchUsers(params: { p?: number; q?: string } = {}): Promise<PageResult<User>> {
  const { data } = await client.get<PageResult<User>>('/admin/users', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function fetchUserEntitlements(userId: string): Promise<{ items: Entitlement[] }> {
  const { data } = await client.get<{ items: Entitlement[] }>(
    `/admin/users/${userId}/entitlements`
  )
  return data
}

export async function updateUserStatus(
  userId: string,
  payload: { status: 'active' | 'disabled'; reason: string }
): Promise<User> {
  const { data } = await client.patch<User>(`/admin/users/${userId}/status`, payload)
  return data
}

export async function updateUserRoles(
  userId: string,
  payload: { roles: string[]; reason: string }
): Promise<void> {
  await client.patch(`/admin/users/${userId}/roles`, payload)
}

export async function fetchAuditLogs(params: {
  p?: number
  q?: string
} = {}): Promise<PageResult<AuditLog>> {
  const { data } = await client.get<PageResult<AuditLog>>('/admin/audit-logs', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}
