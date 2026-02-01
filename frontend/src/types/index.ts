// Market Data Types
export interface TechnicalLevels {
  prior_high: number
  prior_low: number
  prior_close: number
  prior_open: number
  pivot: number
  r1: number
  r2: number
  r3: number
  s1: number
  s2: number
  s3: number
  cam_r3: number
  cam_r4: number
  cam_s3: number
  cam_s4: number
  ema_9: number
  ema_21: number
  ema_50: number
  sma_200: number
  vwap: number
  vwap_upper_1: number
  vwap_lower_1: number
  vwap_upper_2: number
  vwap_lower_2: number
  expected_move: number
  em_high: number
  em_low: number
}

export interface MarketSnapshot {
  spx_price: number
  spx_bid: number
  spx_ask: number
  spx_change: number
  spx_change_pct: number
  vix: number
  vix_change: number
  volatility_regime: 'low' | 'normal' | 'elevated' | 'high' | 'extreme'
  trend: 'bullish' | 'bearish' | 'neutral'
  timestamp: string
  levels: TechnicalLevels
}

// Position Types
export type PositionStatus = 'open' | 'closed' | 'expired' | 'partial'

export interface Position {
  id: number
  symbol: string
  underlying: string
  strategy_name: string
  legs: Record<string, unknown>
  entry_credit: number
  current_value: number
  unrealized_pnl: number
  realized_pnl: number
  max_profit: number
  max_loss: number
  status: PositionStatus
  stop_loss_price: number | null
  take_profit_price: number | null
  opened_at: string
  closed_at: string | null
  greeks: {
    delta: number
    gamma: number
    theta: number
    vega: number
  } | null
}

// Order Types
export type OrderStatus = 'pending' | 'submitted' | 'filled' | 'partial' | 'cancelled' | 'rejected'

export interface Order {
  id: number
  position_id: number
  order_type: string
  side: string
  quantity: number
  price: number
  filled_price: number | null
  status: OrderStatus
  created_at: string
  filled_at: string | null
}

// Strategy Types
export interface StrategyOpportunity {
  strategy_name: string
  display_name: string
  signal_strength: number
  expected_credit: number
  max_profit: number
  max_loss: number
  risk_reward: number
  probability_of_profit: number
  legs: Array<{
    type: 'call' | 'put'
    side: 'buy' | 'sell'
    strike: number
    expiration: string
    price: number
    delta: number
  }>
  recommendation: string
}

// AI Agent Types
export interface AIDecision {
  action: 'execute' | 'wait' | 'skip'
  confidence: number
  reasoning: string
  strategy_name: string | null
  parameters: Record<string, unknown> | null
  timestamp: string
}

// Backtest Types
export interface BacktestResult {
  id: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  strategy_name: string
  start_date: string
  end_date: string
  total_trades: number
  winning_trades: number
  losing_trades: number
  win_rate: number
  total_pnl: number
  total_return_pct: number
  avg_winner: number
  avg_loser: number
  profit_factor: number
  expectancy: number
  max_drawdown: number
  max_drawdown_pct: number
  sharpe_ratio: number
  sortino_ratio: number
  calmar_ratio: number
  avg_hold_time_minutes: number
  equity_curve: Array<{ date: string; equity: number; pnl: number }>
  trades: Array<TradeResult>
  monthly_returns: Record<string, number>
  error_message: string | null
}

export interface TradeResult {
  entry_date: string
  exit_date: string
  entry_price: number
  exit_price: number
  pnl: number
  pnl_pct: number
  hold_time_minutes: number
  exit_reason: string
  vix_at_entry: number
  spx_at_entry: number
}

// Settings Types
export interface TradingSettings {
  enabled: boolean
  simulation_mode: boolean
  max_daily_loss: number
  max_positions: number
  default_quantity: number
  stop_loss_multiplier: number
  take_profit_pct: number
}

export interface AISettings {
  enabled: boolean
  auto_execute: boolean
  confidence_threshold: number
  max_auto_trades_per_day: number
}

export interface StrategySettings {
  enabled: boolean
  wing_width?: number
  min_credit?: number
  max_risk?: number
  delta_target?: number
  stop_loss_pct?: number
  take_profit_pct?: number
  [key: string]: unknown
}

// Daily Stats
export interface DailyStats {
  date: string
  starting_balance: number
  ending_balance: number
  total_pnl: number
  realized_pnl: number
  unrealized_pnl: number
  trades_opened: number
  trades_closed: number
  winning_trades: number
  losing_trades: number
  win_rate: number
  max_drawdown: number
}

// Risk Metrics
export interface RiskMetrics {
  daily_pnl: number
  daily_loss_limit: number
  positions_count: number
  max_positions: number
  portfolio_delta: number
  portfolio_theta: number
  portfolio_vega: number
  risk_utilization: number
}

// WebSocket Message Types
export interface WSMessage {
  type: 'market_update' | 'position_update' | 'order_update' | 'alert' | 'ai_decision'
  data: unknown
  timestamp: string
}

// API Response Types
export interface ApiResponse<T> {
  data: T
  message?: string
  error?: string
}

// Auth Types
export interface User {
  id: number
  email: string
  username: string
  is_active: boolean
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
}
