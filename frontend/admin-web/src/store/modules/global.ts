import { defineStore } from 'pinia'

export const useGlobalStore: any = defineStore('globalStore', {
  // persist: true,
  state: () => {
    return {
      requestCount: 0,
      current_menu_id: ''
    }
  },
  actions: {
    test() {},
    addRequestCount() {
      this.requestCount += 1
    },
    subtrRequestCount() {
      this.requestCount -= 1
    },
    setCurrentMenuID(menu_id: string) {
      this.current_menu_id = menu_id
    }
  }
})
