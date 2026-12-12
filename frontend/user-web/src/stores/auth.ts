import { defineStore } from 'pinia'
import type { AuthSession, User } from '@hw/shared/types'
import { hasAnyRole } from '@hw/shared/utils'
import { changePassword, fetchMe, fetchSessions, login, logout, register, revokeOtherSessions } from '@/api/auth'
import { resetCsrfToken } from '@/api/client'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as User | null,
    initialized: false,
    loading: false,
    sessions: [] as AuthSession[]
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.user),
    username: (state) => state.user?.username || '',
    publicCode: (state) => state.user?.public_code || '',
    roles: (state) => state.user?.roles || [],
    isAdmin: (state) => hasAnyRole(state.user?.roles || [], ['superadmin', 'asset_manager', 'operator', 'auditor'])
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
    async signUp(payload: { username: string; password: string }) {
      return register(payload)
    },
    async signOut() {
      try {
        await logout()
      } finally {
        this.user = null
        this.sessions = []
        resetCsrfToken()
      }
    },
    async loadSessions() {
      this.sessions = await fetchSessions()
      return this.sessions
    },
    async revokeOthers() {
      await revokeOtherSessions()
      await this.loadSessions()
    },
    async updatePassword(payload: { old_password: string; new_password: string }) {
      await changePassword(payload)
      this.user = null
      this.sessions = []
      resetCsrfToken()
    },
    clear() {
      this.user = null
      this.sessions = []
      resetCsrfToken()
    }
  }
})
