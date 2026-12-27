/** API 封装：统一携带 JWT、统一错误提示。 */
const base = ''

async function request(path: string, options: RequestInit = {}) {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', ...(options.headers || {}) }
  const token = localStorage.getItem('token')
  if (token) headers.Authorization = `Bearer ${token}`
  const resp = await fetch(base + path, { ...options, headers })
  if (resp.status === 401 && !path.includes('/auth/login')) {
    localStorage.removeItem('token')
    location.href = '/login'
    throw new Error('未登录')
  }
  const data = await resp.json().catch(() => ({}))
  if (!resp.ok) throw new Error(data?.detail?.message || `请求失败 ${resp.status}`)
  return data
}

export const api = {
  get: (p: string) => request(p),
  post: (p: string, body?: any) => request(p, { method: 'POST', body: JSON.stringify(body ?? {}) }),
  put: (p: string, body?: any) => request(p, { method: 'PUT', body: JSON.stringify(body ?? {}) }),
  del: (p: string) => request(p, { method: 'DELETE' }),
  upload: (p: string, form: FormData) => {
    const token = localStorage.getItem('token')
    return fetch(base + p, { method: 'POST', headers: token ? { Authorization: `Bearer ${token}` } : {}, body: form })
      .then(r => r.json())
  }
}
