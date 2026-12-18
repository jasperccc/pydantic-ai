export class ApiError extends Error {
  code: string
  status: number

  constructor(message: string, code: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError('无法连接到服务，请确认后端已启动', 'network_error', 0)
  }
  if (!res.ok) {
    let code = `http_${res.status}`
    let message = '请求失败，请稍后重试'
    try {
      const data = await res.json()
      if (data?.code) code = data.code
      if (data?.message) message = data.message
    } catch {
      /* ignore */
    }
    throw new ApiError(message, code, res.status)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export function errorMessage(error: unknown, fallback = '请求失败，请稍后重试'): string {
  if (error instanceof Error && error.message) return error.message
  return fallback
}
