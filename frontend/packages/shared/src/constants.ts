import type {
  AssetState,
  CourseStatus,
  EntitlementStatus,
  MappingStatus,
  OrderItemStatus,
  OrderStatus,
  RedeemCodeStatus,
  Role,
  ShopChannel,
  ShopStatus,
  UserStatus
} from './types'

export const ADMIN_PAGE_SIZE = 20
export const PUBLIC_PAGE_SIZE = 12
export const MAX_UPLOAD_BYTES = 500 * 1024 * 1024
export const UPLOAD_CHUNK_BYTES = 8 * 1024 * 1024

export const ROLE_LABELS: Record<Role, string> = {
  superadmin: '超级管理员',
  asset_manager: '课程资产管理员',
  operator: '运营人员',
  auditor: '审计员'
}

export const COURSE_STATUS_LABELS: Record<CourseStatus, string> = {
  draft: '草稿',
  published: '已发布',
  archived: '已归档'
}

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  pending: '待核验',
  paid_verified: '已核验付款',
  partially_refunded: '部分退款',
  refunded: '已退款',
  cancelled: '已取消'
}

export const ORDER_ITEM_STATUS_LABELS: Record<OrderItemStatus, string> = {
  pending: '待核验',
  paid_verified: '已核验付款',
  refunded: '已退款',
  cancelled: '已取消'
}

export const CODE_STATUS_LABELS: Record<RedeemCodeStatus, string> = {
  unused: '未使用',
  redeemed: '已兑换',
  void: '已作废',
  expired: '已过期'
}

export const ENTITLEMENT_STATUS_LABELS: Record<EntitlementStatus, string> = {
  active: '有效',
  revoked: '已撤销',
  expired: '已过期'
}

export const ASSET_STATE_LABELS: Record<AssetState, string> = {
  uploaded: '已上传',
  ready: '可用',
  failed: '不可用'
}

export const SHOP_CHANNEL_LABELS: Record<ShopChannel, string> = {
  taobao: '淘宝',
  douyin: '抖音',
  xiaohongshu: '小红书',
  manual: '其他渠道'
}

export const SHOP_STATUS_LABELS: Record<ShopStatus, string> = {
  active: '启用',
  disabled: '停用'
}

export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  active: '正常',
  disabled: '已停用'
}

export const MAPPING_STATUS_LABELS: Record<MappingStatus, string> = {
  active: '启用',
  disabled: '停用'
}

export const ADMIN_ROLES: Role[] = ['superadmin', 'asset_manager', 'operator', 'auditor']

export const CODE_STATUS_OPTIONS = [
  { label: '全部状态', value: '' },
  { label: '未使用', value: 'unused' },
  { label: '已兑换', value: 'redeemed' },
  { label: '已过期', value: 'expired' },
  { label: '已作废', value: 'void' }
]

// Network cover images for demo courses with empty covers. The UI falls back to CSS covers if an image fails.
export const COURSE_COVER_IMAGES = [
  'https://images.unsplash.com/photo-1456513080510-7bf3a84b82f8?auto=format&fit=crop&w=1200&q=80',
  'https://images.unsplash.com/photo-1521737604893-d14cc237f11d?auto=format&fit=crop&w=1200&q=80',
  'https://images.unsplash.com/photo-1455390582262-044cdead277a?auto=format&fit=crop&w=1200&q=80',
  'https://images.unsplash.com/photo-1499750310107-5fef28a66643?auto=format&fit=crop&w=1200&q=80',
  'https://images.unsplash.com/photo-1434030216411-0b793f4b4173?auto=format&fit=crop&w=1200&q=80',
  'https://images.unsplash.com/photo-1517245386807-bb43f82c33c4?auto=format&fit=crop&w=1200&q=80'
]
