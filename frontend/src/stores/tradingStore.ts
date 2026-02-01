import { create } from 'zustand'
import type { MarketSnapshot, Position, RiskMetrics, AIDecision } from '../types'

interface TradingState {
  // Market Data
  marketSnapshot: MarketSnapshot | null
  isMarketOpen: boolean
  
  // Positions
  positions: Position[]
  activePositions: Position[]
  
  // Risk
  riskMetrics: RiskMetrics | null
  dailyPnL: number
  
  // AI Agent
  aiEnabled: boolean
  autoExecute: boolean
  lastAIDecision: AIDecision | null
  aiDecisionHistory: AIDecision[]
  
  // WebSocket
  wsConnected: boolean
  
  // Actions
  setMarketSnapshot: (snapshot: MarketSnapshot) => void
  setPositions: (positions: Position[]) => void
  addPosition: (position: Position) => void
  updatePosition: (id: number, updates: Partial<Position>) => void
  removePosition: (id: number) => void
  setRiskMetrics: (metrics: RiskMetrics) => void
  setDailyPnL: (pnl: number) => void
  setAIEnabled: (enabled: boolean) => void
  setAutoExecute: (enabled: boolean) => void
  setLastAIDecision: (decision: AIDecision) => void
  addAIDecision: (decision: AIDecision) => void
  setWsConnected: (connected: boolean) => void
  setMarketOpen: (open: boolean) => void
}

export const useTradingStore = create<TradingState>((set) => ({
  // Initial state
  marketSnapshot: null,
  isMarketOpen: false,
  positions: [],
  activePositions: [],
  riskMetrics: null,
  dailyPnL: 0,
  aiEnabled: true,
  autoExecute: false,
  lastAIDecision: null,
  aiDecisionHistory: [],
  wsConnected: false,

  // Actions
  setMarketSnapshot: (snapshot) => set({ marketSnapshot: snapshot }),
  
  setPositions: (positions) => set({ 
    positions,
    activePositions: positions.filter(p => p.status === 'open')
  }),
  
  addPosition: (position) => set((state) => ({
    positions: [...state.positions, position],
    activePositions: position.status === 'open' 
      ? [...state.activePositions, position]
      : state.activePositions
  })),
  
  updatePosition: (id, updates) => set((state) => ({
    positions: state.positions.map(p => 
      p.id === id ? { ...p, ...updates } : p
    ),
    activePositions: state.activePositions.map(p =>
      p.id === id ? { ...p, ...updates } : p
    ).filter(p => p.status === 'open')
  })),
  
  removePosition: (id) => set((state) => ({
    positions: state.positions.filter(p => p.id !== id),
    activePositions: state.activePositions.filter(p => p.id !== id)
  })),
  
  setRiskMetrics: (metrics) => set({ riskMetrics: metrics }),
  
  setDailyPnL: (pnl) => set({ dailyPnL: pnl }),
  
  setAIEnabled: (enabled) => set({ aiEnabled: enabled }),
  
  setAutoExecute: (enabled) => set({ autoExecute: enabled }),
  
  setLastAIDecision: (decision) => set({ lastAIDecision: decision }),
  
  addAIDecision: (decision) => set((state) => ({
    aiDecisionHistory: [decision, ...state.aiDecisionHistory].slice(0, 50),
    lastAIDecision: decision
  })),
  
  setWsConnected: (connected) => set({ wsConnected: connected }),
  
  setMarketOpen: (open) => set({ isMarketOpen: open }),
}))
