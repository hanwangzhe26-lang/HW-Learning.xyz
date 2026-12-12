import { defineStore } from 'pinia'
import type { Role, User } from '@hw/shared/types'
import { hasAnyRole } from '@hw/shared/utils'
import { fetchMe, login, logout } from '@/api/auth'
import { resetCsrfToken } from '@/api/client'

export const useUserStore = defineStore('userStore', {
  state: () => ({
    user: null as User | null,
    initialized: false,
    loading: false
  }),
  getters: {
    isLoggedIn: (state): boolean => Boolean(state.user),
    username: (state): string => state.user?.username || '',
    publicCode: (state): string => state.user?.public_code || '',
    roles: (state): Role[] => state.user?.roles || [],
    isAdmin: (state): boolean =>
      hasAnyRole(state.user?.roles || [], ['superadmin', 'asset_manager', 'operator', 'auditor']),
    displayName: (state): string => state.user?.username || '未登录'
  },
  actions: {
    async bootstrap() {
      if (this.initialized) return
      try {
        this.user = await fetchMe()
      } catch {
        this.user = null
      } finally {
        this.initialized = true
      }
    },
    async signIn(payload: { username: string; password: string }) {
      this.loading = true
      try {
        this.user = await login(payload)
        this.initialized = true
        return this.user
      } finally {
        this.loading = false
      }
    },
    async signOut() {
      try {
        await logout()
      } finally {
        this.user = null
        this.initialized = true
        resetCsrfToken()
      }
    },
    clear() {
      this.user = null
      this.initialized = true
      resetCsrfToken()
    }
  }
})
