import axios from 'axios'
const api = axios.create({ baseURL: '/api' })
api.interceptors.response.use(
  r => r,
  err => { console.error('API error:', err); return Promise.reject(err) }
)
export function useApi() { return api }
