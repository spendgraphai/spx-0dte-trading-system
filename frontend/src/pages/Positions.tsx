import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { 
  ChartBarIcon,
  ArrowPathIcon,
  XMarkIcon,
  AdjustmentsHorizontalIcon
} from '@heroicons/react/24/outline'
import { positionsApi } from '../services/api'
import clsx from 'clsx'
import toast from 'react-hot-toast'
import { format } from 'date-fns'

type FilterStatus = 'all' | 'open' | 'closed'

export default function Positions() {
  const [statusFilter, setStatusFilter] = useState<FilterStatus>('open')
  const [selectedStrategy, setSelectedStrategy] = useState<string>('')
  const [dateRange, setDateRange] = useState({ start: '', end: '' })
  
  const queryClient = useQueryClient()

  // Fetch positions based on filter
  const { data: positionsData, isLoading, refetch } = useQuery({
    queryKey: ['positions', statusFilter, selectedStrategy],
    queryFn: () => {
      if (statusFilter === 'open') {
        return positionsApi.getActive()
      } else if (statusFilter === 'closed') {
        return positionsApi.getClosed({
          strategy: selectedStrategy || undefined,
          start_date: dateRange.start || undefined,
          end_date: dateRange.end || undefined,
        })
      }
      return positionsApi.getAll({ strategy: selectedStrategy || undefined })
    },
  })

  // Exit position mutation
  const exitMutation = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      positionsApi.exit(id, reason),
    onSuccess: () => {
      toast.success('Position exit initiated')
      queryClient.invalidateQueries({ queryKey: ['positions'] })
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.detail || 'Failed to exit position')
    },
  })

  // Get statistics
  const { data: statsData } = useQuery({
    queryKey: ['position-stats'],
    queryFn: () => positionsApi.getStatsByStrategy(30),
  })

  const positions = statusFilter === 'open' 
    ? positionsData?.data?.positions || []
    : positionsData?.data?.positions || positionsData?.data || []

  const statistics = statusFilter === 'closed' 
    ? positionsData?.data?.statistics 
    : null

  const handleExitPosition = (id: number) => {
    if (confirm('Are you sure you want to exit this position?')) {
      exitMutation.mutate({ id, reason: 'manual_exit' })
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Positions</h1>
          <p className="text-dark-400 mt-1">Manage and monitor your trading positions</p>
        </div>
        <button
          onClick={() => refetch()}
          className="btn-secondary flex items-center gap-2"
        >
          <ArrowPathIcon className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="card">
        <div className="flex items-center gap-4 flex-wrap">
          {/* Status Tabs */}
          <div className="flex bg-dark-800 rounded-lg p-1">
            {(['open', 'closed', 'all'] as FilterStatus[]).map((status) => (
              <button
                key={status}
                onClick={() => setStatusFilter(status)}
                className={clsx(
                  'px-4 py-2 rounded-md text-sm font-medium transition-colors capitalize',
                  statusFilter === status
                    ? 'bg-primary-600 text-white'
                    : 'text-dark-400 hover:text-white'
                )}
              >
                {status}
              </button>
            ))}
          </div>

          {/* Strategy Filter */}
          <select
            value={selectedStrategy}
            onChange={(e) => setSelectedStrategy(e.target.value)}
            className="input w-48"
          >
            <option value="">All Strategies</option>
            <option value="iron_condor">Iron Condor</option>
            <option value="bull_put_spread">Bull Put Spread</option>
            <option value="bear_call_spread">Bear Call Spread</option>
            <option value="iron_butterfly">Iron Butterfly</option>
            <option value="long_straddle">Long Straddle</option>
            <option value="long_strangle">Long Strangle</option>
          </select>

          {/* Date Range for Closed */}
          {statusFilter === 'closed' && (
            <>
              <input
                type="date"
                value={dateRange.start}
                onChange={(e) => setDateRange(prev => ({ ...prev, start: e.target.value }))}
                className="input w-40"
                placeholder="Start Date"
              />
              <input
                type="date"
                value={dateRange.end}
                onChange={(e) => setDateRange(prev => ({ ...prev, end: e.target.value }))}
                className="input w-40"
                placeholder="End Date"
              />
            </>
          )}
        </div>
      </div>

      {/* Statistics (for closed positions) */}
      {statistics && (
        <div className="grid grid-cols-6 gap-4">
          <div className="card text-center">
            <p className="text-xs text-dark-400">Total Trades</p>
            <p className="text-xl font-bold text-white">{statistics.total_trades}</p>
          </div>
          <div className="card text-center">
            <p className="text-xs text-dark-400">Win Rate</p>
            <p className="text-xl font-bold text-success-400">
              {(statistics.win_rate * 100).toFixed(1)}%
            </p>
          </div>
          <div className="card text-center">
            <p className="text-xs text-dark-400">Total P&L</p>
            <p className={clsx(
              'text-xl font-bold',
              statistics.total_pnl >= 0 ? 'text-success-400' : 'text-danger-400'
            )}>
              ${statistics.total_pnl.toFixed(2)}
            </p>
          </div>
          <div className="card text-center">
            <p className="text-xs text-dark-400">Avg Winner</p>
            <p className="text-xl font-bold text-success-400">
              ${statistics.avg_winner.toFixed(2)}
            </p>
          </div>
          <div className="card text-center">
            <p className="text-xs text-dark-400">Avg Loser</p>
            <p className="text-xl font-bold text-danger-400">
              ${statistics.avg_loser.toFixed(2)}
            </p>
          </div>
          <div className="card text-center">
            <p className="text-xs text-dark-400">Profit Factor</p>
            <p className="text-xl font-bold text-primary-400">
              {statistics.profit_factor === Infinity ? '∞' : statistics.profit_factor.toFixed(2)}
            </p>
          </div>
        </div>
      )}

      {/* Positions Table */}
      <div className="card">
        {isLoading ? (
          <div className="space-y-4">
            {[...Array(5)].map((_, i) => (
              <div key={i} className="h-16 bg-dark-700 rounded animate-pulse" />
            ))}
          </div>
        ) : positions.length === 0 ? (
          <div className="text-center py-12 text-dark-400">
            <ChartBarIcon className="w-16 h-16 mx-auto mb-4 opacity-50" />
            <p className="text-lg">No positions found</p>
            <p className="text-sm mt-2">
              {statusFilter === 'open' 
                ? 'Start trading to see your active positions here'
                : 'No historical positions match your filters'
              }
            </p>
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Entry Credit</th>
                <th>Current Value</th>
                <th>P&L</th>
                <th>Max P/L</th>
                <th>Status</th>
                <th>Opened</th>
                {statusFilter === 'open' && <th>Actions</th>}
              </tr>
            </thead>
            <tbody>
              {positions.map((position: any) => (
                <tr key={position.id}>
                  <td>
                    <div>
                      <p className="font-medium text-white">{position.strategy_name}</p>
                      <p className="text-xs text-dark-400">{position.symbol}</p>
                    </div>
                  </td>
                  <td className="font-mono">${position.entry_credit.toFixed(2)}</td>
                  <td className="font-mono">${position.current_value.toFixed(2)}</td>
                  <td className={clsx(
                    'font-mono font-medium',
                    (position.unrealized_pnl || position.realized_pnl) >= 0 ? 'profit' : 'loss'
                  )}>
                    ${(position.unrealized_pnl || position.realized_pnl || 0) >= 0 ? '+' : ''}
                    {(position.unrealized_pnl || position.realized_pnl || 0).toFixed(2)}
                  </td>
                  <td>
                    <span className="text-success-400">${position.max_profit.toFixed(2)}</span>
                    <span className="text-dark-500 mx-1">/</span>
                    <span className="text-danger-400">-${Math.abs(position.max_loss).toFixed(2)}</span>
                  </td>
                  <td>
                    <span className={clsx(
                      'badge',
                      position.status === 'open' ? 'badge-success' :
                      position.status === 'closed' ? 'badge-neutral' :
                      'badge-warning'
                    )}>
                      {position.status}
                    </span>
                  </td>
                  <td className="text-dark-400 text-sm">
                    {format(new Date(position.opened_at), 'MMM dd, HH:mm')}
                  </td>
                  {statusFilter === 'open' && (
                    <td>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleExitPosition(position.id)}
                          className="p-1.5 text-danger-400 hover:bg-danger-500/20 rounded transition-colors"
                          title="Exit Position"
                        >
                          <XMarkIcon className="w-4 h-4" />
                        </button>
                        <button
                          className="p-1.5 text-primary-400 hover:bg-primary-500/20 rounded transition-colors"
                          title="Adjust Position"
                        >
                          <AdjustmentsHorizontalIcon className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Strategy Performance (for all positions) */}
      {statsData?.data && Object.keys(statsData.data).length > 0 && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Strategy Performance (Last 30 Days)</h3>
          </div>
          <div className="grid grid-cols-3 gap-4">
            {Object.entries(statsData.data).map(([strategy, stats]: [string, any]) => (
              <div key={strategy} className="p-4 bg-dark-800 rounded-lg">
                <h4 className="font-medium text-white mb-3">{strategy}</h4>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-dark-400">Trades</span>
                    <span className="text-white">{stats.trades}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-dark-400">Win Rate</span>
                    <span className="text-success-400">{(stats.win_rate * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-dark-400">Total P&L</span>
                    <span className={stats.total_pnl >= 0 ? 'profit' : 'loss'}>
                      ${stats.total_pnl.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-dark-400">ROI</span>
                    <span className={stats.roi >= 0 ? 'profit' : 'loss'}>
                      {stats.roi.toFixed(1)}%
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
