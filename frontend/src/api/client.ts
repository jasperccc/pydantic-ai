export class ApiError extends Error {
  code: string
  status: number

  constructor(message: string, code: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

/** 任何接口返回 401 时通知外层（AuthGate 监听后切回登录页）。 */
export function reportUnauthorized() {
  window.dispatchEvent(new Event('wb:unauthorized'))
}

async function parseError(res: Response): Promise<{ code: string; message: string }> {
  let code = `http_${res.status}`
  let message = '请求失败，请稍后重试'
  try {
    const data = (await res.clone().json()) as { code?: unknown; message?: unknown }
    if (typeof data?.code === 'string' && data.code) code = data.code
    if (typeof data?.message === 'string' && data.message) message = data.message
  } catch {
    /* 非 JSON 响应保持默认文案 */
  }
  return { code, message }
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError('无法连接到服务，请确认后端已启动', 'network_error', 0)
  }
  if (!res.ok) {
    const { code, message } = await parseError(res)
    if (res.status === 401 && !url.startsWith('/api/auth/')) reportUnauthorized()
    throw new ApiError(message, code, res.status)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

/**
 * 文件内容 / 下载这类非 JSON 资源请求：和 request() 一样解析错误，并在 401 时通知切回登录页，
 * 避免会话过期时浏览器直接停在 JSON 错误页或显示裂图。
 */
export async function fetchResource(url: string, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError('无法连接到服务，请确认后端已启动', 'network_error', 0)
  }
  if (!res.ok) {
    const { code, message } = await parseError(res)
    if (res.status === 401) reportUnauthorized()
    throw new ApiError(message, code, res.status)
  }
  return res
}

export function errorMessage(error: unknown, fallback = '请求失败，请稍后重试'): string {
  if (error instanceof Error && error.message) return error.message
  return fallback
}

/**
 * 给 AI SDK 的聊天传输用：非 2xx 时把后端的 {"code","message"} 解析成可读的 Error，
 * 而不是把整段 JSON 原样显示在错误条里（会话忙、预算不足等错误都走这里）。
 */
export async function chatFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(input, init)
  } catch {
    throw new Error('无法连接到服务，请确认后端已启动')
  }
  if (res.ok) return res
  if (res.status === 401) reportUnauthorized()
  let message = `请求失败，请稍后重试（${res.status}）`
  try {
    const data = (await res.clone().json()) as { message?: unknown }
    if (typeof data?.message === 'string' && data.message) message = data.message
  } catch {
    /* 非 JSON 响应保持默认文案 */
  }
  throw new Error(message)
}
