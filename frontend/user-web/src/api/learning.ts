import type { PlayGrant, Progress } from '@hw/shared/types'
import { client } from './client'

export async function createPlaySession(
  lessonId: string,
  replaceExisting = false
): Promise<PlayGrant> {
  const { data } = await client.post<PlayGrant>(`/lessons/${lessonId}/play-sessions`, {
    replace_existing: replaceExisting
  })
  return data
}

export async function heartbeatPlaySession(sessionId: string): Promise<{ expires_at: string }> {
  const { data } = await client.post<{ expires_at: string }>(
    `/play-sessions/${sessionId}/heartbeat`
  )
  return data
}

export async function endPlaySession(sessionId: string): Promise<void> {
  await client.post(`/play-sessions/${sessionId}/end`)
}

export async function fetchProgress(lessonId: string): Promise<Progress> {
  const { data } = await client.get<Progress>(`/lessons/${lessonId}/progress`)
  return data
}

export async function saveProgress(
  lessonId: string,
  positionSeconds: number
): Promise<{ ok: boolean; position_seconds: number; completed: boolean }> {
  const { data } = await client.put(`/lessons/${lessonId}/progress`, {
    position_seconds: Math.max(0, Math.round(positionSeconds))
  })
  return data
}
