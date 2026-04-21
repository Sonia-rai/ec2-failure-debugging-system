import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export const healthCheck = () => api.get('/health')

export const listInstances = (region) => api.get('/instances', { params: { region } })

export const analyzeInstance = (payload) => api.post('/analyze', payload)
