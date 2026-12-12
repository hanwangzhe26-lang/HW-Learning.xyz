import type { AuthSession, CsrfResponse, LoginResponse, User } from '@hw/shared/types'
import { client, ensureCsrf } from './client'

export async function fetchCsrf(): Promise<CsrfResponse> {
  const { data } = await client.get<CsrfResponse>('/auth/csrf')
  return data
}

export async function register(payload: { username: string; password: string }): Promise<User> {
  await ensureCsrf()
  const { data } = await client.post<User>('/auth/register', payload)
  return data
}

export async function login(payload: { username: string; password: string }): Promise<LoginResponse> {
  await ensureCsrf()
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

export async function fetchSessions(): Promise<AuthSession[]> {
  const { data } = await client.get<AuthSession[]>('/auth/sessions')
  return data
}

export async function revokeOtherSessions(): Promise<void> {
  await client.post('/auth/sessions/revoke-others')
}

export async function changePassword(payload: {
  old_password: string
  new_password: string
}): Promise<void> {
  await client.post('/auth/password/change', payload)
}
