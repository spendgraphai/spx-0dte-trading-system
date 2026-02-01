import { useQuery } from '@tanstack/react-query'
import { 
  ArrowTrendingUpIcon, 
  ArrowTrendingDownIcon,
  BoltIcon,
  ChartBarIcon,
  CurrencyDollarIcon,
  ShieldCheckIcon
} from '@heroicons/react/24/outline'
import { useTradingStore } from '../stores/tradingStore'
import { marketApi, tradingApi, positionsApi } from '../services/api'
import clsx from 'clsx'

// Stat Card Component
function StatCard({ 
  title, 
  value, 
  change, 
  icon: Icon, 
  color = 'primary' 
}: { 
  title: string
  value: string | number
  change?: string
  icon: React.ElementType
  color?: 'primary' | 'success' | 'danger' | 'warning'
}) {
  const colorClasses = {
    primary: 'from-primary-500/20 to-primary-600/20 border-primary-500/30',
    success: 'from-success-500/20 to-success-600/20 border-success-500/30',
    danger: 'from-danger-500/20 to-danger-600/20 border-danger-500/30',
    warning: 'from-warning-500/20 to-warning-600/20 border-warning-500/30',
  }
  
  const iconColors = {
    primary: 'text-primary-400',
    success: 'text-success-400',
    danger: 'text-danger-400',
    warning: 'text-warning-400',
  }

  return (
    <div className={clsx(
      'card bg-gradient-to-br border',
      colorClasses[color]
    )}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-dark-400 text-sm">{title}</p>
          <p className="text-2xl font-bold text-white mt-1">{value}</p>
          {change && (
            <p className={clsx(
              'text-sm mt-1',
              change.startsWith('+') ? 'profit' : change.startsWith('-') ? 'loss' : 'neutral'
            )}>
              {change}
            </p>
          )}
        </div>
        <div className={clsx('p-2 rounded-lg bg-dark-800/50', iconColors[color])}>
          <Icon className="w-6 h-6" />
        </div>
      </div>
    </div>
  )
}

// Technical Levels Component
function TechnicalLevels() {
  const { data: levels } = useQuery({
    queryKey: ['technical-levels'],
    queryFn: () => marketApi.getLevels(),
    refetchInterval: 30000,
  })

  const marketSnapshot = useTradingStore((state) => state.marketSnapshot)
  const currentPrice = marketSnapshot?.spx_price || 0

  if (!levels?.data) {
    return (
      <div className="card animate-pulse">
        <div className="h-64 bg-dark-700 rounded" />
      </div>
    )
  }

  const { pivot_points, vwap, expected_move, key_levels } = levels.data

  const allLevels = [
    { name: 'R3', value: pivot_points.r3, type: 'resistance' },
    { name: 'R2', value: pivot_points.r2, type: 'resistance' },
    { name: 'R1', value: pivot_points.r1, type: 'resistance' },
    { name: 'EM High', value: expected_move.high, type: 'expected' },
    { name: 'VWAP +2σ', value: vwap.upper_2, type: 'vwap' },
    { name: 'VWAP +1σ', value: vwap.upper_1, type: 'vwap' },
    { name: 'Pivot', value: pivot_points.pivot, type: 'pivot' },
    { name: 'VWAP', value: vwap.vwap, type: 'vwap' },
    { name: 'VWAP -1σ', value: vwap.lower_1, type: 'vwap' },
    { name: 'VWAP -2σ', value: vwap.lower_2, type: 'vwap' },
    { name: 'S1', value: pivot_points.s1, type: 'support' },
    { name: 'EM Low', value: expected_move.low, type: 'expected' },
    { name: 'S2', value: pivot_points.s2, type: 'support' },
    { name: 'S3', value: pivot_points.s3, type: 'support' },
  ].sort((a, b) => b.value - a.value)

  const levelColors = {
    resistance: 'text-danger-400',
    support: 'text-success-400',
    pivot: 'text-warning-400',
    vwap: 'text-primary-400',
    expected: 'text-purple-400',
  }

  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">Technical Levels</h3>
        <span className="badge-primary">Live</span>
      </div>
      <div className="space-y-2 max-h-80 overflow-y-auto">
        {allLevels.map((level) => (
          <div 
            key={level.name}
            className={clsx(
              'flex items-center justify-between py-1.5 px-2 rounded',
              Math.abs(currentPrice - level.value) < 5 && 'bg-primary-500/10 border-l-2 border-primary-500'
            )}
          >
            <span className={clsx('text-sm font-medium', levelColors[level.type as keyof typeof levelColors])}>
              {level.name}
            </span>
            <span className="font-mono text-white">{level.value.toFixed(2)}</span>
            <span className={clsx(
              'text-xs font-mono',
              currentPrice > level.value ? 'text-success-400' : 'text-danger-400'
            )}>
              {currentPrice > level.value ? '+' : ''}{(currentPrice - level.value).toFixed(2)}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

// Active Positions Component
function ActivePositions() {
  const { data: positionsData, isLoading } = useQuery({
    queryKey: ['active-positions'],
    queryFn: () => positionsApi.getActive(),
    refetchInterval: 5000,
  })

  if (isLoading) {
    return (
      <div className="card animate-pulse">
        <div className="h-48 bg-dark-700 rounded" />
      </div>
    )
  }

  const { positions = [], portfolio_greeks = {} } = positionsData?.data || {}

  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">Active Positions ({positions.length})</h3>
      </div>
      
      {positions.length === 0 ? (
        <div className="text-center py-8 text-dark-400">
          <ChartBarIcon className="w-12 h-12 mx-auto mb-2 opacity-50" />
          <p>No active positions</p>
        </div>
      ) : (
        <>
          <div className="space-y-3 max-h-64 overflow-y-auto">
            {positions.map((pos: any) => (
              <div key={pos.id} className="p-3 bg-dark-800 rounded-lg">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-medium text-white">{pos.strategy_name}</span>
                  <span className={clsx(
                    'font-mono',
                    pos.unrealized_pnl >= 0 ? 'profit' : 'loss'
                  )}>
                    ${pos.unrealized_pnl >= 0 ? '+' : ''}{pos.unrealized_pnl.toFixed(2)}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm text-dark-400">
                  <span>Entry: ${pos.entry_credit.toFixed(2)}</span>
                  <span>Max: ${pos.max_profit.toFixed(2)} / -${Math.abs(pos.max_loss).toFixed(2)}</span>
                </div>
              </div>
            ))}
          </div>
          
          {/* Portfolio Greeks */}
          <div className="mt-4 pt-4 border-t border-dark-700">
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <p className="text-xs text-dark-400">Delta</p>
                <p className="font-mono text-white">{portfolio_greeks.delta?.toFixed(2) || '0.00'}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Theta</p>
                <p className="font-mono text-success-400">{portfolio_greeks.theta?.toFixed(2) || '0.00'}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Vega</p>
                <p className="font-mono text-primary-400">{portfolio_greeks.vega?.toFixed(2) || '0.00'}</p>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

// AI Agent Panel
function AIAgentPanel() {
  const lastDecision = useTradingStore((state) => state.lastAIDecision)
  const aiEnabled = useTradingStore((state) => state.aiEnabled)

  return (
    <div className="card">
      <div className="card-header">
        <div className="flex items-center gap-2">
          <BoltIcon className="w-5 h-5 text-warning-400" />
          <h3 className="card-title">AI Agent</h3>
        </div>
        <span className={clsx(
          'badge',
          aiEnabled ? 'badge-success' : 'badge-neutral'
        )}>
          {aiEnabled ? 'Active' : 'Paused'}
        </span>
      </div>

      {lastDecision ? (
        <div>
          <div className="flex items-center justify-between mb-3">
            <span className={clsx(
              'badge',
              lastDecision.action === 'execute' ? 'badge-success' :
              lastDecision.action === 'wait' ? 'badge-warning' : 'badge-neutral'
            )}>
              {lastDecision.action.toUpperCase()}
            </span>
            <span className="text-sm text-dark-400">
              {new Date(lastDecision.timestamp).toLocaleTimeString()}
            </span>
          </div>
          
          <div className="mb-3">
            <div className="flex items-center justify-between text-sm mb-1">
              <span className="text-dark-400">Confidence</span>
              <span className="text-white">{(lastDecision.confidence * 100).toFixed(0)}%</span>
            </div>
            <div className="h-2 bg-dark-700 rounded-full overflow-hidden">
              <div 
                className={clsx(
                  'h-full rounded-full transition-all',
                  lastDecision.confidence > 0.7 ? 'bg-success-500' :
                  lastDecision.confidence > 0.5 ? 'bg-warning-500' : 'bg-danger-500'
                )}
                style={{ width: `${lastDecision.confidence * 100}%` }}
              />
            </div>
          </div>

          <p className="text-sm text-dark-300">{lastDecision.reasoning}</p>
          
          {lastDecision.strategy_name && (
            <div className="mt-3 p-2 bg-dark-800 rounded">
              <span className="text-xs text-dark-400">Recommended: </span>
              <span className="text-sm text-primary-400">{lastDecision.strategy_name}</span>
            </div>
          )}
        </div>
      ) : (
        <div className="text-center py-6 text-dark-400">
          <p>Waiting for market data...</p>
        </div>
      )}
    </div>
  )
}

// Main Dashboard
export default function Dashboard() {
  const marketSnapshot = useTradingStore((state) => state.marketSnapshot)
  
  const { data: riskData } = useQuery({
    queryKey: ['risk-metrics'],
    queryFn: () => tradingApi.getRiskMetrics(),
    refetchInterval: 10000,
  })

  const { data: dailyData } = useQuery({
    queryKey: ['daily-summary'],
    queryFn: () => tradingApi.getDailySummary(),
    refetchInterval: 30000,
  })

  const risk = riskData?.data || {}
  const daily = dailyData?.data || {}

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="text-dark-400 mt-1">Real-time SPX 0DTE trading overview</p>
        </div>
        <div className="flex items-center gap-2">
          {marketSnapshot?.trend === 'bullish' ? (
            <ArrowTrendingUpIcon className="w-6 h-6 text-success-400" />
          ) : marketSnapshot?.trend === 'bearish' ? (
            <ArrowTrendingDownIcon className="w-6 h-6 text-danger-400" />
          ) : null}
          <span className="text-white capitalize">{marketSnapshot?.trend || 'Neutral'} Trend</span>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          title="Daily P&L"
          value={`$${(daily.total_pnl || 0).toFixed(2)}`}
          change={`${(daily.total_pnl || 0) >= 0 ? '+' : ''}${((daily.total_pnl || 0) / 1000 * 100).toFixed(2)}%`}
          icon={CurrencyDollarIcon}
          color={(daily.total_pnl || 0) >= 0 ? 'success' : 'danger'}
        />
        <StatCard
          title="Win Rate"
          value={`${((daily.win_rate || 0) * 100).toFixed(0)}%`}
          change={`${daily.winning_trades || 0}W / ${daily.losing_trades || 0}L`}
          icon={ChartBarIcon}
          color="primary"
        />
        <StatCard
          title="Risk Utilization"
          value={`${((risk.risk_utilization || 0) * 100).toFixed(0)}%`}
          change={`${risk.positions_count || 0}/${risk.max_positions || 5} positions`}
          icon={ShieldCheckIcon}
          color={(risk.risk_utilization || 0) > 0.8 ? 'danger' : 'success'}
        />
        <StatCard
          title="VIX Level"
          value={marketSnapshot?.vix?.toFixed(2) || '---'}
          change={marketSnapshot?.volatility_regime?.toUpperCase() || ''}
          icon={BoltIcon}
          color={
            marketSnapshot?.volatility_regime === 'high' || marketSnapshot?.volatility_regime === 'extreme' 
              ? 'danger' 
              : marketSnapshot?.volatility_regime === 'elevated' 
                ? 'warning' 
                : 'primary'
          }
        />
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-3 gap-6">
        {/* Left Column - Levels */}
        <TechnicalLevels />
        
        {/* Middle Column - Positions */}
        <ActivePositions />
        
        {/* Right Column - AI Agent */}
        <AIAgentPanel />
      </div>

      {/* Market Conditions */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Market Conditions</h3>
        </div>
        <div className="grid grid-cols-5 gap-4 text-center">
          <div>
            <p className="text-xs text-dark-400">Volatility</p>
            <p className={clsx(
              'text-lg font-medium capitalize',
              marketSnapshot?.volatility_regime === 'low' ? 'text-success-400' :
              marketSnapshot?.volatility_regime === 'normal' ? 'text-primary-400' :
              marketSnapshot?.volatility_regime === 'elevated' ? 'text-warning-400' :
              'text-danger-400'
            )}>
              {marketSnapshot?.volatility_regime || 'N/A'}
            </p>
          </div>
          <div>
            <p className="text-xs text-dark-400">Trend</p>
            <p className={clsx(
              'text-lg font-medium capitalize',
              marketSnapshot?.trend === 'bullish' ? 'text-success-400' :
              marketSnapshot?.trend === 'bearish' ? 'text-danger-400' :
              'text-dark-300'
            )}>
              {marketSnapshot?.trend || 'N/A'}
            </p>
          </div>
          <div>
            <p className="text-xs text-dark-400">Expected Move</p>
            <p className="text-lg font-medium text-white">
              ±{marketSnapshot?.levels?.expected_move?.toFixed(2) || '0.00'}
            </p>
          </div>
          <div>
            <p className="text-xs text-dark-400">Distance to Support</p>
            <p className="text-lg font-medium text-success-400">
              {/* Would calculate from nearest support */}
              +12.50
            </p>
          </div>
          <div>
            <p className="text-xs text-dark-400">Distance to Resistance</p>
            <p className="text-lg font-medium text-danger-400">
              {/* Would calculate from nearest resistance */}
              -8.25
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
