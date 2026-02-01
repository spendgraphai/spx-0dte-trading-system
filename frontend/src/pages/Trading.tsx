import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { 
  BoltIcon,
  MagnifyingGlassIcon,
  PlayIcon,
  SparklesIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline'
import { tradingApi, marketApi } from '../services/api'
import { useTradingStore } from '../stores/tradingStore'
import clsx from 'clsx'
import toast from 'react-hot-toast'

// Strategy Card Component
function StrategyCard({ 
  opportunity, 
  onExecute, 
  isExecuting 
}: { 
  opportunity: any
  onExecute: () => void
  isExecuting: boolean
}) {
  return (
    <div className="card hover:border-primary-500/50 transition-colors">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-lg font-semibold text-white">{opportunity.display_name}</h3>
          <p className="text-sm text-dark-400">{opportunity.strategy_name}</p>
        </div>
        <div className={clsx(
          'px-3 py-1 rounded-full text-sm font-medium',
          opportunity.signal_strength > 0.7 ? 'bg-success-500/20 text-success-400' :
          opportunity.signal_strength > 0.5 ? 'bg-warning-500/20 text-warning-400' :
          'bg-dark-600 text-dark-300'
        )}>
          {(opportunity.signal_strength * 100).toFixed(0)}% Signal
        </div>
      </div>

      {/* Legs */}
      <div className="mb-4 p-3 bg-dark-800 rounded-lg">
        <p className="text-xs text-dark-400 mb-2">Trade Legs</p>
        <div className="space-y-1">
          {opportunity.legs?.map((leg: any, idx: number) => (
            <div key={idx} className="flex items-center justify-between text-sm">
              <span className={clsx(
                leg.side === 'sell' ? 'text-danger-400' : 'text-success-400'
              )}>
                {leg.side.toUpperCase()} {leg.type.toUpperCase()} @ {leg.strike}
              </span>
              <span className="text-dark-300">${leg.price.toFixed(2)}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div>
          <p className="text-xs text-dark-400">Expected Credit</p>
          <p className="text-lg font-mono text-success-400">
            ${opportunity.expected_credit.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-xs text-dark-400">Risk/Reward</p>
          <p className="text-lg font-mono text-white">
            1:{opportunity.risk_reward.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-xs text-dark-400">Max Profit</p>
          <p className="font-mono text-success-400">${opportunity.max_profit.toFixed(2)}</p>
        </div>
        <div>
          <p className="text-xs text-dark-400">Max Loss</p>
          <p className="font-mono text-danger-400">-${Math.abs(opportunity.max_loss).toFixed(2)}</p>
        </div>
      </div>

      {/* Probability */}
      <div className="mb-4">
        <div className="flex items-center justify-between text-sm mb-1">
          <span className="text-dark-400">Probability of Profit</span>
          <span className="text-white">{(opportunity.probability_of_profit * 100).toFixed(0)}%</span>
        </div>
        <div className="h-2 bg-dark-700 rounded-full overflow-hidden">
          <div 
            className="h-full bg-success-500 rounded-full"
            style={{ width: `${opportunity.probability_of_profit * 100}%` }}
          />
        </div>
      </div>

      {/* Recommendation */}
      <p className="text-sm text-dark-300 mb-4">
        {opportunity.recommendation}
      </p>

      {/* Execute Button */}
      <button
        onClick={onExecute}
        disabled={isExecuting}
        className="btn-primary w-full flex items-center justify-center gap-2"
      >
        <PlayIcon className="w-4 h-4" />
        {isExecuting ? 'Executing...' : 'Execute Trade'}
      </button>
    </div>
  )
}

// AI Agent Decision Panel
function AIDecisionPanel() {
  const marketSnapshot = useTradingStore((state) => state.marketSnapshot)
  const lastDecision = useTradingStore((state) => state.lastAIDecision)
  const addAIDecision = useTradingStore((state) => state.addAIDecision)

  const decisionMutation = useMutation({
    mutationFn: (marketData: any) => tradingApi.getAIDecision(marketData),
    onSuccess: (response) => {
      addAIDecision(response.data)
      if (response.data.action === 'execute') {
        toast.success(`AI recommends: ${response.data.strategy_name}`)
      }
    },
    onError: () => {
      toast.error('Failed to get AI decision')
    },
  })

  const handleGetDecision = () => {
    if (!marketSnapshot) {
      toast.error('No market data available')
      return
    }
    decisionMutation.mutate({
      spx_price: marketSnapshot.spx_price,
      vix: marketSnapshot.vix,
      trend: marketSnapshot.trend,
      volatility_regime: marketSnapshot.volatility_regime,
    })
  }

  return (
    <div className="card">
      <div className="card-header">
        <div className="flex items-center gap-2">
          <SparklesIcon className="w-5 h-5 text-warning-400" />
          <h3 className="card-title">AI Agent Analysis</h3>
        </div>
      </div>

      <button
        onClick={handleGetDecision}
        disabled={decisionMutation.isPending}
        className="btn-warning w-full mb-4 flex items-center justify-center gap-2"
      >
        <BoltIcon className="w-4 h-4" />
        {decisionMutation.isPending ? 'Analyzing...' : 'Get AI Recommendation'}
      </button>

      {lastDecision && (
        <div className="p-4 bg-dark-800 rounded-lg">
          <div className="flex items-center justify-between mb-3">
            <span className={clsx(
              'badge',
              lastDecision.action === 'execute' ? 'badge-success' :
              lastDecision.action === 'wait' ? 'badge-warning' : 'badge-neutral'
            )}>
              {lastDecision.action.toUpperCase()}
            </span>
            <span className="text-sm text-dark-400">
              {(lastDecision.confidence * 100).toFixed(0)}% confidence
            </span>
          </div>

          <p className="text-sm text-dark-300 mb-3">
            {lastDecision.reasoning}
          </p>

          {lastDecision.strategy_name && (
            <div className="p-2 bg-primary-500/10 rounded border border-primary-500/30">
              <span className="text-sm text-primary-400">
                Recommended: {lastDecision.strategy_name}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// Main Trading Page
export default function Trading() {
  const [selectedStrategy, setSelectedStrategy] = useState<string>('')
  const queryClient = useQueryClient()

  // Fetch available strategies
  const { data: strategiesData } = useQuery({
    queryKey: ['strategies'],
    queryFn: () => tradingApi.getStrategies(),
  })

  // Scan for opportunities
  const { data: opportunitiesData, isLoading, refetch } = useQuery({
    queryKey: ['opportunities', selectedStrategy],
    queryFn: () => tradingApi.scanOpportunities(selectedStrategy || undefined),
    refetchInterval: 30000,
  })

  // Execute trade mutation
  const executeMutation = useMutation({
    mutationFn: (strategyName: string) => tradingApi.executeTrade(strategyName),
    onSuccess: () => {
      toast.success('Trade executed successfully!')
      queryClient.invalidateQueries({ queryKey: ['positions'] })
      refetch()
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.detail || 'Failed to execute trade')
    },
  })

  const strategies = strategiesData?.data || []
  const opportunities = opportunitiesData?.data?.opportunities || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Trading</h1>
          <p className="text-dark-400 mt-1">Scan for opportunities and execute trades</p>
        </div>
        <button
          onClick={() => refetch()}
          className="btn-secondary flex items-center gap-2"
        >
          <ArrowPathIcon className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {/* Strategy Filter */}
      <div className="card">
        <div className="flex items-center gap-4">
          <MagnifyingGlassIcon className="w-5 h-5 text-dark-400" />
          <select
            value={selectedStrategy}
            onChange={(e) => setSelectedStrategy(e.target.value)}
            className="input flex-1"
          >
            <option value="">All Strategies</option>
            {strategies.map((strategy: any) => (
              <option key={strategy.name} value={strategy.name}>
                {strategy.display_name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Opportunities */}
        <div className="col-span-2 space-y-4">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <BoltIcon className="w-5 h-5 text-warning-400" />
            Trading Opportunities
          </h2>

          {isLoading ? (
            <div className="grid grid-cols-2 gap-4">
              {[...Array(4)].map((_, i) => (
                <div key={i} className="card animate-pulse">
                  <div className="h-64 bg-dark-700 rounded" />
                </div>
              ))}
            </div>
          ) : opportunities.length === 0 ? (
            <div className="card text-center py-12">
              <MagnifyingGlassIcon className="w-16 h-16 mx-auto mb-4 text-dark-600" />
              <h3 className="text-lg font-medium text-white mb-2">No Opportunities Found</h3>
              <p className="text-dark-400">
                The market conditions don't match any strategy criteria right now.
                <br />
                Try selecting a different strategy or wait for better conditions.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-4">
              {opportunities.map((opp: any, idx: number) => (
                <StrategyCard
                  key={`${opp.strategy_name}-${idx}`}
                  opportunity={opp}
                  onExecute={() => executeMutation.mutate(opp.strategy_name)}
                  isExecuting={executeMutation.isPending}
                />
              ))}
            </div>
          )}
        </div>

        {/* AI Panel */}
        <div>
          <AIDecisionPanel />

          {/* Quick Stats */}
          <div className="card mt-4">
            <h3 className="text-sm font-medium text-dark-400 mb-3">Today's Activity</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-dark-300">Trades Executed</span>
                <span className="text-white font-mono">3</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-dark-300">Scans Run</span>
                <span className="text-white font-mono">47</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-dark-300">AI Decisions</span>
                <span className="text-white font-mono">12</span>
              </div>
            </div>
          </div>

          {/* Strategy Legend */}
          <div className="card mt-4">
            <h3 className="text-sm font-medium text-dark-400 mb-3">Strategy Types</h3>
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-success-500" />
                <span className="text-dark-300">Credit Strategies (Income)</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-primary-500" />
                <span className="text-dark-300">Debit Strategies (Direction)</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-warning-500" />
                <span className="text-dark-300">Volatility Strategies</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
