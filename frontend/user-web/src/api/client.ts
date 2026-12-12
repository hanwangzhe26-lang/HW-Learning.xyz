import axios, { type AxiosInstance, type AxiosRequestConfig } from 'axios'

const baseURL = '/api/v1'

let csrfToken = ''
let csrfPromise: Promise<string> | null = null
let unauthorizedHandler: (() => void) | null = null

export const client: AxiosInstance = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 20000,
  headers: { Accept: 'application/json' }
})

export function onUnauthorized(handler: () => void): void {
  unauthorizedHandler = handler
}

export async function ensureCsrf(force = false): Promise<string> {
  if (csrfToken && !force) return csrfToken
  if (csrfPromise) return csrfPromise
  csrfPromise = axios
    .get<{ csrf_token: string }>(`${baseURL}/auth/csrf`, { withCredentials: true, timeout: 10000 })
    .then((response) => {
      csrfToken = response.data.csrf_token
      return csrfToken
    })
    .finally(() => {
      csrfPromise = null
    })
  return csrfPromise
}

client.interceptors.request.use(async (config) => {
  const method = (config.method || 'get').toUpperCase()
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const token = await ensureCsrf()
    config.headers = config.headers || {}
    config.headers['X-CSRF-Token'] = token
  }
  return config
})

client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status
    const code = error.response?.data?.code
    const config = error.config as (AxiosRequestConfig & { _csrfRetried?: boolean }) | undefined
    if (status === 403 && code === 'CSRF_REJECTED' && config && !config._csrfRetried) {
      config._csrfRetried = true
      await ensureCsrf(true)
      return client.request(config)
    }
    if (status === 401) {
      csrfToken = ''
      unauthorizedHandler?.()
    }
    return Promise.reject(error)
  }
)

export function setCsrfToken(token: string): void {
  csrfToken = token
}

export function resetCsrfToken(): void {
  csrfToken = ''
}
