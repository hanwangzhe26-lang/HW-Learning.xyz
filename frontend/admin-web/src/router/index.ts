import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

export const Layout = () => import('@/layout/Layout.vue')

const ALL_ADMIN_ROLES = ['superadmin', 'asset_manager', 'operator', 'auditor']
const CONTENT_ROLES = ['superadmin', 'asset_manager', 'operator', 'auditor']
const ASSET_ROLES = ['superadmin', 'asset_manager']
const TRADE_ROLES = ['superadmin', 'operator', 'auditor']
const USER_ROLES = ['superadmin', 'operator', 'auditor']
const AUDIT_ROLES = ['superadmin', 'auditor']

export const constantRouterMap: AppRouteRecordRaw[] = [
  {
    path: '/',
    component: Layout,
    redirect: '/dashboard',
    name: 'Root',
    meta: { hidden: true }
  },
  {
    path: '/login',
    component: () => import('@/views/Login/index.vue'),
    name: 'Login',
    meta: { hidden: true, title: '登录', noTagsView: true }
  },
  {
    path: '/403',
    component: () => import('@/views/Error/403.vue'),
    name: 'Forbidden',
    meta: { hidden: true, title: '无权访问', noTagsView: true }
  },
  {
    path: '/404',
    component: () => import('@/views/Error/404.vue'),
    name: 'NotFound',
    meta: { hidden: true, title: '页面不存在', noTagsView: true }
  },
  {
    path: '/500',
    component: () => import('@/views/Error/500.vue'),
    name: 'ServerError',
    meta: { hidden: true, title: '服务异常', noTagsView: true }
  },
  {
    path: '/redirect',
    name: 'RedirectRoot',
    component: Layout,
    meta: { hidden: true },
    children: [
      {
        path: '/redirect/:path(.*)',
        name: 'RedirectView',
        component: () => import('@/views/Redirect/index.vue'),
        meta: { hidden: true }
      }
    ]
  }
]

export const asyncRouterMap: AppRouteRecordRaw[] = [
  {
    path: '/dashboard',
    name: 'DashboardRoot',
    component: Layout,
    redirect: '/dashboard/index',
    meta: { title: '数据看板', roles: ALL_ADMIN_ROLES },
    children: [
      {
        path: 'index',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard/index.vue'),
        meta: { title: '数据看板', icon: '', affix: true, roles: ALL_ADMIN_ROLES }
      }
    ]
  },
  {
    path: '/content',
    name: 'ContentRoot',
    component: Layout,
    redirect: '/content/courses',
    meta: { title: '内容管理', roles: CONTENT_ROLES },
    children: [
      {
        path: 'courses',
        name: 'Courses',
        component: () => import('@/views/Courses/index.vue'),
        meta: { title: '课程管理', roles: CONTENT_ROLES }
      },
      {
        path: 'assets',
        name: 'Assets',
        component: () => import('@/views/Assets/index.vue'),
        meta: { title: '视频资产', roles: ASSET_ROLES }
      }
    ]
  },
  {
    path: '/trade',
    name: 'TradeRoot',
    component: Layout,
    redirect: '/trade/orders',
    meta: { title: '交易管理', roles: TRADE_ROLES },
    children: [
      {
        path: 'orders',
        name: 'Orders',
        component: () => import('@/views/Orders/index.vue'),
        meta: { title: '订单管理', roles: TRADE_ROLES }
      },
      {
        path: 'shops',
        name: 'Shops',
        component: () => import('@/views/Shops/index.vue'),
        meta: { title: '店铺管理', roles: TRADE_ROLES }
      },
      {
        path: 'mappings',
        name: 'Mappings',
        component: () => import('@/views/Mappings/index.vue'),
        meta: { title: '商品映射', roles: TRADE_ROLES }
      },
      {
        path: 'redeem-codes',
        name: 'RedeemCodes',
        component: () => import('@/views/RedeemCodes/index.vue'),
        meta: { title: '兑换码', roles: TRADE_ROLES }
      }
    ]
  },
  {
    path: '/users',
    name: 'UsersRoot',
    component: Layout,
    redirect: '/users/list',
    meta: { title: '用户与权益', roles: USER_ROLES },
    children: [
      {
        path: 'list',
        name: 'Users',
        component: () => import('@/views/Users/index.vue'),
        meta: { title: '用户管理', roles: USER_ROLES }
      },
      {
        path: 'entitlements',
        name: 'Entitlements',
        component: () => import('@/views/Entitlements/index.vue'),
        meta: { title: '学习权限', roles: USER_ROLES }
      }
    ]
  },
  {
    path: '/system',
    name: 'SystemRoot',
    component: Layout,
    redirect: '/system/audit-logs',
    meta: { title: '系统', roles: AUDIT_ROLES },
    children: [
      {
        path: 'audit-logs',
        name: 'AuditLogs',
        component: () => import('@/views/AuditLogs/index.vue'),
        meta: { title: '操作记录', roles: AUDIT_ROLES }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes: (constantRouterMap as unknown as RouteRecordRaw[]).concat(
    asyncRouterMap as unknown as RouteRecordRaw[]
  ),
  scrollBehavior: () => ({ left: 0, top: 0 })
})

export default router
