export type Role = 'superadmin' | 'asset_manager' | 'operator' | 'auditor'

export type CourseStatus = 'draft' | 'published' | 'archived'
export type LessonStatus = 'active' | 'archived'
export type AssetState = 'uploaded' | 'ready' | 'failed'
export type ShopChannel = 'taobao' | 'douyin' | 'xiaohongshu' | 'manual'
export type ShopMode = 'manual' | 'not_connected'
export type ShopStatus = 'active' | 'disabled'
export type OrderSource = 'manual' | 'demo'
export type OrderStatus = 'pending' | 'paid_verified' | 'partially_refunded' | 'refunded' | 'cancelled'
export type OrderItemStatus = 'pending' | 'paid_verified' | 'refunded' | 'cancelled'
export type RedeemCodeStatus = 'unused' | 'redeemed' | 'void' | 'expired'
export type EntitlementStatus = 'active' | 'revoked' | 'expired'
export type PlaySessionStatus = 'active' | 'expired' | 'revoked'
export type UserStatus = 'active' | 'disabled'
export type MappingStatus = 'active' | 'disabled'

export interface User {
  id: string
  username: string
  public_code: string
  status: UserStatus
  roles: Role[]
  created_at?: string
}

export interface AuthSession {
  id: string
  current: boolean
  expires_at: string
  last_seen_at: string
}

export interface Course {
  id: string
  code: string
  title: string
  description: string
  cover: string
  status: CourseStatus
  created_at: string
  lessons?: Lesson[]
  entitlement_id?: string
  progress?: Progress[]
}

export interface Lesson {
  id: string
  course_id: string
  title: string
  sort_order: number
  asset_id: string | null
  duration: number
  status: LessonStatus
  created_at: string
  media_revision?: string
}

export interface VideoAsset {
  id: string
  provider: string
  provider_file_id: string | null
  sha256: string
  size_bytes: number
  mime: string
  state: AssetState
  uploaded_by: string
  created_at: string
  lesson_count?: number
}

export interface Shop {
  id: string
  channel: ShopChannel
  external_shop_id: string
  mode: ShopMode
  status: ShopStatus
  created_at: string
}

export interface Mapping {
  id: string
  shop_id: string
  external_sku: string
  course_id: string
  status: MappingStatus
  created_at: string
  course_title?: string
  course_code?: string
  shop_channel?: ShopChannel
  external_shop_id?: string
}

export interface OrderItem {
  id: string
  order_id: string
  external_line_id: string
  sku: string
  course_id: string
  quantity: 1
  amount: number
  status: OrderItemStatus
  created_at: string
  course_title?: string
  course_code?: string
  external_order_id?: string
}

export interface Order {
  id: string
  shop_id: string
  external_order_id: string
  source: OrderSource
  status: OrderStatus
  amount: number
  currency: string
  verified_by: string | null
  paid_at: string | null
  created_at: string
  items?: OrderItem[]
  shop_channel?: ShopChannel
  external_shop_id?: string
}

export interface RedeemCode {
  id: string
  order_item_id: string
  course_id: string
  key_version: string
  status: RedeemCodeStatus
  expires_at: string
  redeemed_by: string | null
  redeemed_at: string | null
  created_at: string
  course_title?: string
  course_code?: string
  external_line_id?: string
  external_order_id?: string
  plaintext?: string
  notice?: string
}

export interface Entitlement {
  id: string
  user_id: string
  course_id: string
  order_item_id: string
  redeem_code_id: string
  status: EntitlementStatus
  granted_at: string
  expires_at: string | null
  revoked_at: string | null
  reason: string | null
  created_at: string
  course_title?: string
  course_code?: string
  public_code?: string
  external_line_id?: string
  external_order_id?: string
}

export interface Progress {
  lesson_id: string
  position_seconds: number
  completed: boolean
}

export interface PlayGrant {
  session_id: string
  media_url: string
  expires_at: string
  watermark: string
  media_revision: string
}

export interface AuditLog {
  id: string
  actor_id: string | null
  action: string
  target_type: string
  target_id: string
  result: string
  reason: string
  request_id: string
  created_at: string
}

export interface DashboardData {
  courses: number
  active_entitlements: number
  unused_codes: number
  revoked_entitlements: number
  orders: number
  channel_orders: Array<{ channel: ShopChannel | string; count: number }>
  integrations: Record<string, string>
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface ApiErrorBody {
  code: string
  message: string
  request_id?: string
}

export interface HealthData {
  status: string
  database: string
  video_provider: string
  channels: string
  cloud: string
  environment: string
  test_media_only: boolean
}

export interface CsrfResponse {
  csrf_token: string
}

export interface LoginResponse extends User {}

export interface RedeemResult {
  course_id: string
  entitlement_id: string
}
