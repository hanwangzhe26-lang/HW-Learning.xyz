import { defineStore } from 'pinia'
import type { Course } from '@hw/shared/types'
import { fetchCourse, fetchCourses, fetchMyCourses } from '@/api/catalog'
import { errorMessage } from '@hw/shared/utils'

export const useCatalogStore = defineStore('catalog', {
  state: () => ({
    courses: [] as Course[],
    total: 0,
    page: 1,
    query: '',
    loading: false,
    error: '',
    detail: null as Course | null,
    detailLoading: false,
    detailError: '',
    myCourses: [] as Course[],
    myLoading: false,
    myError: ''
  }),
  actions: {
    async loadCourses(page = 1, query = '') {
      this.loading = true
      this.error = ''
      this.page = page
      this.query = query
      try {
        const data = await fetchCourses({ p: page, q: query })
        this.courses = data.items
        this.total = data.total
      } catch (error) {
        this.error = errorMessage(error, '课程加载失败，请稍后重试')
        this.courses = []
        this.total = 0
      } finally {
        this.loading = false
      }
    },
    async loadCourse(courseId: string) {
      this.detailLoading = true
      this.detailError = ''
      this.detail = null
      try {
        this.detail = await fetchCourse(courseId)
      } catch (error) {
        this.detailError = errorMessage(error, '课程加载失败，请稍后重试')
      } finally {
        this.detailLoading = false
      }
    },
    async loadMyCourses() {
      this.myLoading = true
      this.myError = ''
      try {
        const data = await fetchMyCourses()
        this.myCourses = data.items
      } catch (error) {
        this.myError = errorMessage(error, '我的课程加载失败')
        this.myCourses = []
      } finally {
        this.myLoading = false
      }
    }
  }
})
