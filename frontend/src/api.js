import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

// Auto-attach JWT to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('rag_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-logout on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('rag_token')
      localStorage.removeItem('rag_user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// ── Auth ──────────────────────────────────────────────────
export const login = (username, password) =>
  api.post('/auth/login', { username, password })

export const getMe = () => api.get('/auth/me')
export const getUsers = () => api.get('/auth/users')
export const createUser = (data) => api.post('/auth/users', data)

// ── Ingestion ─────────────────────────────────────────────
export const uploadFile = (file, department, useGeminiVision = false) => {
  const form = new FormData()
  form.append('file', file)
  form.append('department', department)
  form.append('use_gemini_vision', useGeminiVision)
  return api.post('/ingest/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
export const getJobStatus = (jobId) => api.get(`/ingest/status/${jobId}`)
export const listDocuments = () => api.get('/ingest/documents')
export const deleteDocument = (source_name) => api.delete('/ingest/documents', { data: { source_name } })
export const getIngestStats = () => api.get('/ingest/stats')

// ── Query ─────────────────────────────────────────────────
export const queryRAG = (question) =>
  api.post('/query/', { question, stream: false })

export const clearMemory = () => api.post('/query/clear-memory')

// Streaming query — returns async SSE events
export const streamQuery = async (question, onToken, onSources, onDone, onError) => {
  const token = localStorage.getItem('rag_token')
  const response = await fetch('/api/query/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ question, stream: true }),
  })

  if (!response.ok) {
    onError?.(`Server error: ${response.status}`)
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue
      try {
        const event = JSON.parse(line.slice(6))
        if (event.type === 'token') onToken?.(event.data)
        else if (event.type === 'sources') onSources?.(JSON.parse(event.data))
        else if (event.type === 'done') onDone?.()
        else if (event.type === 'error') onError?.(event.data)
      } catch (_) {}
    }
  }
}

// ── Admin ─────────────────────────────────────────────────
export const getAdminStats = () => api.get('/admin/stats')
export const runEval = () => api.post('/admin/eval/run')
export const getEvalResults = () => api.get('/admin/eval/results')
export const getEvalStatus = () => api.get('/admin/eval/status')

export default api
