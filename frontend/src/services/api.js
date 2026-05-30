import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:5000/api'

const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json'
  },
  timeout: 30000
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error.response?.data || error.message)
    return Promise.reject(error.response?.data || error)
  }
)

export const api = {
  getHealth: () => apiClient.get('/health').then(r => r.data),

  getParts: (params = {}) => apiClient.get('/parts', { params }).then(r => r.data),
  getPart: (id) => apiClient.get(`/parts/${id}`).then(r => r.data),
  createPart: (data) => apiClient.post('/parts', data).then(r => r.data),
  updatePart: (id, data) => apiClient.put(`/parts/${id}`, data).then(r => r.data),
  deletePart: (id) => apiClient.delete(`/parts/${id}`).then(r => r.data),
  getPartTypes: () => apiClient.get('/parts/types').then(r => r.data),

  getCircuits: (params = {}) => apiClient.get('/circuits', { params }).then(r => r.data),
  getCircuit: (id) => apiClient.get(`/circuits/${id}`).then(r => r.data),
  createCircuit: (data) => apiClient.post('/circuits', data).then(r => r.data),
  updateCircuit: (id, data) => apiClient.put(`/circuits/${id}`, data).then(r => r.data),
  deleteCircuit: (id) => apiClient.delete(`/circuits/${id}`).then(r => r.data),
  getCircuitParts: (id) => apiClient.get(`/circuits/${id}/parts`).then(r => r.data),

  parseSBML: (data) => apiClient.post('/sbml/parse', data).then(r => r.data),
  buildSBML: (data) => apiClient.post('/sbml/build', data).then(r => r.data),

  simulate: (data) => apiClient.post('/simulate', data).then(r => r.data),
  getSteadyStates: (data) => apiClient.post('/simulate/steady-state', data).then(r => r.data),
  parameterScan: (data) => apiClient.post('/simulate/parameter-scan', data).then(r => r.data),
  getSimulations: (params = {}) => apiClient.get('/simulations', { params }).then(r => r.data),
  getSimulation: (id) => apiClient.get(`/simulations/${id}`).then(r => r.data),

  checkEnzymes: (data) => apiClient.post('/enzyme-check', data).then(r => r.data),
  batchCheckEnzymes: (data) => apiClient.post('/enzyme-check/batch', data).then(r => r.data),
  getEnzymes: () => apiClient.get('/enzymes').then(r => r.data),
  getCommonEnzymes: () => apiClient.get('/enzymes/common').then(r => r.data),

  generateOpentronsProtocol: (data) => apiClient.post('/opentrons/generate-protocol', data).then(r => r.data),
  getOpentronsJobs: () => apiClient.get('/opentrons/jobs').then(r => r.data),
  getOpentronsJob: (id) => apiClient.get(`/opentrons/jobs/${id}`).then(r => r.data),
  checkRobotHealth: (data) => apiClient.post('/opentrons/robot/health', data).then(r => r.data),
  uploadToRobot: (data) => apiClient.post('/opentrons/robot/upload', data).then(r => r.data),
  runOnRobot: (data) => apiClient.post('/opentrons/robot/run', data).then(r => r.data),
}

export default api
