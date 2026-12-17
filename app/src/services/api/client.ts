import { API_BASE } from '../config'

// Token 管理
export const tokenStorage = {
  get: () => localStorage.getItem('access_token'),
  set: (token: string) => localStorage.setItem('access_token', token),
  remove: () => localStorage.removeItem('access_token'),
}

export class ApiError extends Error {
  code?: number
  status: number

  constructor(message: string, options: { code?: number; status: number }) {
    super(message)
    this.name = 'ApiError'
    this.code = options.code
    this.status = options.status
  }
}

interface ApiResponseBody {
  code?: number
  message?: string
  data?: unknown
}

class ApiClient {
  private baseUrl: string

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  private getHeaders(): Record<string, string> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    const token = tokenStorage.get()
    if (token) headers['Authorization'] = `Bearer ${token}`
    return headers
  }

  private async handleResponse<T>(res: Response): Promise<T> {
    const json = (await res.json().catch(() => null)) as ApiResponseBody | null
    const code = json?.code

    // 401：先无条件清除本地登录信息，再避免在 /login 页面循环跳转
    if (res.status === 401 || code === 401) {
      tokenStorage.remove()
      localStorage.removeItem('user')
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
      throw new ApiError(json?.message || '未登录或 token 已过期', { code: 401, status: res.status })
    }

    // 403：不清除登录态，派发可见错误提示
    if (res.status === 403 || code === 403) {
      const message = json?.message || '无权限执行该操作'
      window.dispatchEvent(new CustomEvent('cg:api-error', { detail: message }))
      throw new ApiError(message, { code: 403, status: res.status })
    }

    if (!res.ok) {
      const message = json?.message || `API Error: ${res.status}`
      window.dispatchEvent(new CustomEvent('cg:api-error', { detail: message }))
      throw new ApiError(`API Error: ${res.status}`, { status: res.status })
    }

    // 其他非 200 业务码
    if (code !== undefined && code !== 200 && code !== 0) {
      const message = json?.message || '请求失败'
      window.dispatchEvent(new CustomEvent('cg:api-error', { detail: message }))
      throw new ApiError(message, { code, status: res.status })
    }

    return (json?.data !== undefined ? json.data : json) as T
  }

  async get<T>(path: string, options?: { params?: Record<string, unknown> }): Promise<T> {
    const url = new URL(`${this.baseUrl}${path}`)
    if (options?.params) {
      Object.entries(options.params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          url.searchParams.set(key, String(value))
        }
      })
    }
    const res = await fetch(url.toString(), { headers: this.getHeaders() })
    return this.handleResponse<T>(res)
  }

  async post<T>(path: string, body?: unknown): Promise<T> {
    const isFormData = body instanceof FormData
    const headers = this.getHeaders()
    if (isFormData) delete headers['Content-Type'] // let browser set multipart boundary
    const res = await fetch(`${this.baseUrl}${path}`, {
      method: 'POST',
      headers,
      body: isFormData ? body : body ? JSON.stringify(body) : undefined,
    })
    return this.handleResponse<T>(res)
  }

  async put<T>(path: string, body?: unknown): Promise<T> {
    const res = await fetch(`${this.baseUrl}${path}`, {
      method: 'PUT',
      headers: this.getHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    })
    return this.handleResponse<T>(res)
  }

  async delete<T>(path: string): Promise<T> {
    const res = await fetch(`${this.baseUrl}${path}`, {
      method: 'DELETE',
      headers: this.getHeaders(),
    })
    return this.handleResponse<T>(res)
  }
}

export const apiClient = new ApiClient(API_BASE)
