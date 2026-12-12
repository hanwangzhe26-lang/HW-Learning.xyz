import { defineStore } from 'pinia'
import { asyncRouterMap, constantRouterMap } from '@/router'
import type { Role } from '@hw/shared/types'
import { hasAnyRole } from '@hw/shared/utils'

export interface PermissionState {
  routers: AppRouteRecordRaw[]
  addRouters: AppRouteRecordRaw[]
  isAddRouters: boolean
  menuTabRouters: AppRouteRecordRaw[]
}

function filterRoutes(routes: AppRouteRecordRaw[], roles: Role[]): AppRouteRecordRaw[] {
  const result: AppRouteRecordRaw[] = []
  for (const route of routes) {
    const meta = (route.meta || {}) as Record<string, any>
    if (Array.isArray(meta.roles) && meta.roles.length && !hasAnyRole(roles, meta.roles)) {
      continue
    }
    const next: AppRouteRecordRaw = { ...route }
    if (route.children) {
      next.children = filterRoutes(route.children, roles)
      if (route.children.length && !next.children.length) continue
    }
    result.push(next)
  }
  return result
}

export const usePermissionStore = defineStore('permission', {
  state: (): PermissionState => ({
    routers: [],
    addRouters: [],
    isAddRouters: false,
    menuTabRouters: []
  }),
  getters: {
    getRouters(): AppRouteRecordRaw[] {
      return this.routers
    },
    getAddRouters(): AppRouteRecordRaw[] {
      return this.addRouters
    },
    getIsAddRouters(): boolean {
      return this.isAddRouters
    },
    getMenuTabRouters(): AppRouteRecordRaw[] {
      return this.menuTabRouters
    }
  },
  actions: {
    generateRoutes(roles: Role[]) {
      const filtered = filterRoutes(asyncRouterMap, roles)
      this.addRouters = filtered
      this.routers = constantRouterMap.concat(filtered)
      this.isAddRouters = true
    },
    setIsAddRouters(value: boolean) {
      this.isAddRouters = value
    },
    setMenuTabRouters(routers: AppRouteRecordRaw[]) {
      this.menuTabRouters = routers
    }
  }
})
