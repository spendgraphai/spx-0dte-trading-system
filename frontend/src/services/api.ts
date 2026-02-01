import axios from 'axios'
import { useAuthStore } from '../stores/authStore'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
api.interceptors.request.use(
  (config) => {
    const tokens = useAuthStore.getState().tokens
    if (tokens?.access_token) {
      config.headers.Authorization = `Bearer ${tokens.access_token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// Response interceptor
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    
    // If 401 and not already retrying
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true
      
      try {
        await useAuthStore.getState().refreshToken()
        const tokens = useAuthStore.getState().tokens
        
        if (tokens?.access_token) {
          originalRequest.headers.Authorization = `Bearer ${tokens.access_token}`
          return api(originalRequest)
        }
      } catch {
        useAuthStore.getState().logout()
      }
    }
    
    return Promise.reject(error)
  }
)

export default api

// API functions
export const marketApi = {
  getSnapshot: () => api.get('/api/market/snapshot'),
  getSPX: () => api.get('/api/market/spx'),
  getVIX: () => api.get('/api/market/vix'),
  getLevels: () => api.get('/api/market/levels'),
  getTrend: () => api.get('/api/market/trend'),
  getOptionChain: (params: { underlying?: string; expiration?: string; strike_range?: number }) =>
    api.get('/api/market/options/chain', { params }),
  getExpirations: (underlying?: string) => 
    api.get('/api/market/options/expirations', { params: { underlying } }),
}

export const positionsApi = {
  getAll: (params?: { status?: string; strategy?: string; limit?: number }) =>
    api.get('/api/positions/', { params }),
  getActive: () => api.get('/api/positions/active'),
  getById: (id: number) => api.get(`/api/positions/${id}`),
  exit: (id: number, reason?: string) => 
    api.post(`/api/positions/${id}/exit`, { reason }),
  updateStops: (id: number, stopLoss?: number, takeProfit?: number) =>
    api.put(`/api/positions/${id}/stops`, { stop_loss: stopLoss, take_profit: takeProfit }),
  getClosed: (params?: { start_date?: string; end_date?: string; strategy?: string; limit?: number }) =>
    api.get('/api/positions/history/closed', { params }),
  getStatsByStrategy: (days?: number) =>
    api.get('/api/positions/stats/by-strategy', { params: { days } }),
}

export const tradingApi = {
  getStrategies: () => api.get('/api/trading/strategies'),
  scanOpportunities: (strategy?: string) => 
    api.get('/api/trading/scan', { params: { strategy_name: strategy } }),
  executeTrade: (strategyName: string, params?: Record<string, unknown>) =>
    api.post('/api/trading/execute', { strategy_name: strategyName, ...params }),
  exitTrade: (positionId: number, reason?: string) =>
    api.post('/api/trading/exit', { position_id: positionId, reason }),
  getAIDecision: (marketData: Record<string, unknown>) =>
    api.post('/api/trading/agent/decide', market_data),
  getAIHistory: (limit?: number) =>
    api.get('/api/trading/agent/history', { params: { limit } }),
  getDailySummary: () => api.get('/api/trading/daily-summary'),
  getRiskMetrics: () => api.get('/api/trading/risk-metrics'),
}

export const backtestApi = {
  run: (params: {
    strategy_name: string
    start_date: string
    end_date: string
    initial_capital?: number
    max_daily_trades?: number
    strategy_params?: Record<string, unknown>
  }) => api.post('/api/backtest/run', params),
  getById: (id: string) => api.get(`/api/backtest/${id}`),
  list: (params?: { strategy?: string; status?: string; limit?: number }) =>
    api.get('/api/backtest/', { params }),
  delete: (id: string) => api.delete(`/api/backtest/${id}`),
  getEquityCurve: (id: string) => api.get(`/api/backtest/${id}/equity-curve`),
  getTrades: (id: string, outcome?: string) =>
    api.get(`/api/backtest/${id}/trades`, { params: { outcome } }),
}

export const settingsApi = {
  getAll: () => api.get('/api/settings/'),
  getTrading: () => api.get('/api/settings/trading'),
  updateTrading: (settings: Partial<{
    enabled: boolean
    simulation_mode: boolean
    max_daily_loss: number
    max_positions: number
    default_quantity: number
  }>) => api.put('/api/settings/trading', settings),
  getStrategies: () => api.get('/api/settings/strategies'),
  updateStrategy: (name: string, settings: Record<string, unknown>) =>
    api.put(`/api/settings/strategies/${name}`, { strategy_name: name, ...settings }),
  toggleStrategy: (name: string) => api.post(`/api/settings/strategies/${name}/toggle`),
  getAI: () => api.get('/api/settings/ai'),
  updateAI: (settings: Partial<{
    enabled: boolean
    auto_execute: boolean
    confidence_threshold: number
    max_auto_trades_per_day: number
  }>) => api.put('/api/settings/ai', settings),
  getNotifications: () => api.get('/api/settings/notifications'),
  updateNotifications: (settings: Record<string, unknown>) =>
    api.put('/api/settings/notifications', settings),
  testNotification: (channel: string) => api.post(`/api/settings/notifications/test/${channel}`),
  getStatus: () => api.get('/api/settings/status'),
  reset: () => api.post('/api/settings/reset'),
  export: () => api.get('/api/settings/export'),
  import: (settings: Record<string, unknown>) => api.post('/api/settings/import', settings),
}
