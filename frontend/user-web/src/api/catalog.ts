import type { Course } from '@hw/shared/types'
import { client } from './client'

export interface CourseListResponse {
  items: Course[]
  total: number
}

export async function fetchCourses(params: { p?: number; q?: string } = {}): Promise<CourseListResponse> {
  const { data } = await client.get<CourseListResponse>('/courses', {
    params: { p: params.p || 1, q: params.q || '' }
  })
  return data
}

export async function fetchCourse(courseId: string): Promise<Course> {
  const { data } = await client.get<Course>(`/courses/${courseId}`)
  return data
}

export async function fetchMyCourses(): Promise<CourseListResponse> {
  const { data } = await client.get<CourseListResponse>('/me/courses')
  return data
}

export async function redeemCode(code: string): Promise<{ course_id: string; entitlement_id: string }> {
  const { data } = await client.post('/redeem', { code })
  return data
}
