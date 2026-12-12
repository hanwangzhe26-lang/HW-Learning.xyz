import type { LoginResponse, User } from '@hw/shared/types'
import { client } from './client'

export async function login(payload: { username: string; password: string }): Promise<LoginResponse> {
  const { data } = await client.post<LoginResponse>('/auth/login', payload)
  return data
}

export async function fetchMe(): Promise<User> {
  const { data } = await client.get<User>('/auth/me')
  return data
}

export async function logout(): Promise<void> {
  await client.post('/auth/logout')
}
