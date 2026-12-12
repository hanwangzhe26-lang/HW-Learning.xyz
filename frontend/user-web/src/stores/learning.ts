import { defineStore } from 'pinia'
import type { PlayGrant } from '@hw/shared/types'
import { createPlaySession, endPlaySession, heartbeatPlaySession, saveProgress } from '@/api/learning'

export const useLearningStore = defineStore('learning', {
  state: () => ({
    grant: null as PlayGrant | null,
    heartbeatTimer: null as number | null,
    lastSavedAt: 0,
    saving: false
  }),
  actions: {
    async start(lessonId: string, replaceExisting = false) {
      this.grant = await createPlaySession(lessonId, replaceExisting)
      this.startHeartbeat()
      return this.grant
    },
    startHeartbeat() {
      this.stopHeartbeat()
      this.heartbeatTimer = window.setInterval(async () => {
        if (!this.grant) return
        try {
          await heartbeatPlaySession(this.grant.session_id)
        } catch {
          this.stopHeartbeat()
        }
      }, 30000)
    },
    stopHeartbeat() {
      if (this.heartbeatTimer !== null) {
        window.clearInterval(this.heartbeatTimer)
        this.heartbeatTimer = null
      }
    },
    async end() {
      this.stopHeartbeat()
      if (this.grant) {
        try {
          await endPlaySession(this.grant.session_id)
        } catch {
          // 会话可能已过期，忽略结束失败。
        }
      }
      this.grant = null
    },
    async persistProgress(lessonId: string, position: number) {
      if (this.saving) return
      this.saving = true
      try {
        await saveProgress(lessonId, position)
        this.lastSavedAt = Date.now()
      } finally {
        this.saving = false
      }
    }
  }
})
