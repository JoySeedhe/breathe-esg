import axios from 'axios'

const SESSION_STORAGE_KEY = 'breathe_session'

/**
 * Retrieve the current session object from localStorage.
 * @returns {{ token: string, client_slug: string, username: string, role: string } | null}
 */
export function getSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY) || 'null')
  } catch {
    return null
  }
}

/**
 * Persist a session object to localStorage after successful login.
 * @param {object} sessionData - The payload returned by the login endpoint.
 */
export function saveSession(sessionData) {
  localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(sessionData))
}

/**
 * Remove the session from localStorage, effectively signing the user out.
 */
export function clearSession() {
  localStorage.removeItem(SESSION_STORAGE_KEY)
}

/**
 * Build authentication headers from the current session.
 * Sends both Authorization (token) and X-Client-ID (slug) to satisfy
 * both the DRF token authenticator and the ClientMiddleware fallback.
 * @returns {Record<string, string>}
 */
function buildAuthHeaders() {
  const session = getSession()
  const headers = {}
  if (session?.token) headers['Authorization'] = `Token ${session.token}`
  if (session?.client_slug) headers['X-Client-ID'] = session.client_slug
  return headers
}

const apiClient = axios.create({ baseURL: '/api' })

apiClient.interceptors.request.use((config) => {
  config.headers = { ...config.headers, ...buildAuthHeaders() }
  return config
})

/**
 * Authenticate with username + password and persist the returned session.
 * @param {string} username
 * @param {string} password
 * @returns {Promise<{ token: string, client_slug: string, username: string, role: string }>}
 */
export async function login(username, password) {
  const response = await axios.post('/api/auth/login/', { username, password })
  saveSession(response.data)
  return response.data
}

/**
 * Upload a raw data file for parsing.
 * @param {File} file - The file selected by the user.
 * @param {'SAP' | 'UTILITY' | 'TRAVEL'} sourceType
 * @returns {Promise<object>} The created RawDataSource with row_count and error_count.
 */
export async function uploadFile(file, sourceType) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('source_type', sourceType)
  const response = await apiClient.post('/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return response.data
}

/**
 * Fetch a paginated, filtered list of NormalizedRecords.
 * @param {object} params - Filter/pagination params (status, scope, source_type, search, page).
 * @returns {Promise<{ count: number, results: object[] }>}
 */
export async function fetchRecords(params = {}) {
  const response = await apiClient.get('/records/', { params })
  return response.data
}

/**
 * Fetch the full detail of a single NormalizedRecord including metadata and audit trail.
 * @param {string} recordId - UUID of the record.
 * @returns {Promise<object>}
 */
export async function fetchRecordDetail(recordId) {
  const response = await apiClient.get(`/records/${recordId}/`)
  return response.data
}

/**
 * Approve or reject a batch of records in a single request.
 * @param {string[]} recordIds - Array of record UUIDs.
 * @param {'approve' | 'reject'} action
 * @param {string} [comment] - Optional analyst comment stored in the audit trail.
 * @returns {Promise<{ updated: number, skipped: number, errors: string[] }>}
 */
export async function batchAction(recordIds, action, comment = '') {
  const response = await apiClient.post('/records/batch-action/', {
    ids: recordIds,
    action,
    comment,
  })
  return response.data
}

/**
 * Lock an APPROVED record, making it permanently immutable for audit.
 * @param {string} recordId - UUID of the record.
 * @returns {Promise<object>} The updated record detail.
 */
export async function lockRecord(recordId) {
  const response = await apiClient.post(`/records/${recordId}/lock/`)
  return response.data
}

/**
 * Fetch aggregate counts by status, scope, source, and a list of recent uploads.
 * @returns {Promise<{ total: number, by_status: object, by_scope: object, by_source: object, recent_uploads: object[] }>}
 */
export async function fetchStats() {
  const response = await apiClient.get('/stats/')
  return response.data
}

export default apiClient
