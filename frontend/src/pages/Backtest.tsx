import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { 
  BeakerIcon,
  PlayIcon,
  TrashIcon,
  ChartBarIcon,
  ArrowDownTrayIcon
} from '@heroicons/react/24/outline'
import { backtestApi } from '../services/api'
import clsx from 'clsx'
import toast from 'react-hot-toast'
import { format, subMonths } from 'date-fns'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine
} from 'recharts'

// Backtest Form
function BacktestForm({ onSubmit, isLoading }: { onSubmit: (data: any) => void; isLoading: boolean }) {
  const [formData, setFormData] = useState({
    strategy_name: 'iron_condor',
    start_date: format(subMonths(new Date(), 3), 'yyyy-MM-dd'),
    end_date: format(new Date(), 'yyyy-MM-dd'),
    initial_capital: 100000,
    max_daily_trades: 5,
    max_vix: 35,
    min_vix: 12,
    stop_loss_pct: 1.5,
    take_profit_pct: 0.5,
  })

  const strategies = [
    { value: 'iron_condor', label: 'Iron Condor' },
    { value: 'bull_put_spread', label: 'Bull Put Spread' },
    { value: 'bear_call_spread', label: 'Bear Call Spread' },
    { value: 'iron_butterfly', label: 'Iron Butterfly' },
    { value: 'long_straddle', label: 'Long Straddle' },
    { value: 'long_strangle', label: 'Long Strangle' },
  ]

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit(formData)
  }

  return (
    <form onSubmit={handleSubmit} className="card">
      <div className="card-header">
        <h3 className="card-title">Backtest Configuration</h3>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Strategy</label>
          <select
            value={formData.strategy_name}
            onChange={(e) => setFormData({ ...formData, strategy_name: e.target.value })}
            className="input"
          >
            {strategies.map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="label">Initial Capital</label>
          <input
            type="number"
            value={formData.initial_capital}
            onChange={(e) => setFormData({ ...formData, initial_capital: parseInt(e.target.value) })}
            className="input"
            min={10000}
            step={10000}
          />
        </div>

        <div>
          <label className="label">Start Date</label>
          <input
            type="date"
            value={formData.start_date}
            onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
            className="input"
          />
        </div>

        <div>
          <label className="label">End Date</label>
          <input
            type="date"
            value={formData.end_date}
            onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
            className="input"
          />
        </div>

        <div>
          <label className="label">Max Daily Trades</label>
          <input
            type="number"
            value={formData.max_daily_trades}
            onChange={(e) => setFormData({ ...formData, max_daily_trades: parseInt(e.target.value) })}
            className="input"
            min={1}
            max={20}
          />
        </div>

        <div>
          <label className="label">VIX Range</label>
          <div className="flex items-center gap-2">
            <input
              type="number"
              value={formData.min_vix}
              onChange={(e) => setFormData({ ...formData, min_vix: parseFloat(e.target.value) })}
              className="input w-20"
              min={5}
              max={80}
            />
            <span className="text-dark-400">to</span>
            <input
              type="number"
              value={formData.max_vix}
              onChange={(e) => setFormData({ ...formData, max_vix: parseFloat(e.target.value) })}
              className="input w-20"
              min={5}
              max={80}
            />
          </div>
        </div>

        <div>
          <label className="label">Stop Loss (%)</label>
          <input
            type="number"
            value={formData.stop_loss_pct}
            onChange={(e) => setFormData({ ...formData, stop_loss_pct: parseFloat(e.target.value) })}
            className="input"
            min={0.5}
            max={5}
            step={0.1}
          />
        </div>

        <div>
          <label className="label">Take Profit (%)</label>
          <input
            type="number"
            value={formData.take_profit_pct}
            onChange={(e) => setFormData({ ...formData, take_profit_pct: parseFloat(e.target.value) })}
            className="input"
            min={0.1}
            max={1}
            step={0.1}
          />
        </div>
      </div>

      <button
        type="submit"
        disabled={isLoading}
        className="btn-primary w-full mt-4 flex items-center justify-center gap-2"
      >
        <PlayIcon className="w-4 h-4" />
        {isLoading ? 'Running Backtest...' : 'Run Backtest'}
      </button>
    </form>
  )
}

// Backtest Results
function BacktestResults({ result }: { result: any }) {
  if (!result) return null

  const isCompleted = result.status === 'completed'

  return (
    <div className="space-y-4">
      {/* Status */}
      <div className="card">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <BeakerIcon className="w-6 h-6 text-primary-400" />
            <div>
              <h3 className="font-semibold text-white">{result.strategy_name}</h3>
              <p className="text-sm text-dark-400">
                {result.start_date} to {result.end_date}
              </p>
            </div>
          </div>
          <span className={clsx(
            'badge',
            result.status === 'completed' ? 'badge-success' :
            result.status === 'running' ? 'badge-warning' :
            result.status === 'failed' ? 'badge-danger' : 'badge-neutral'
          )}>
            {result.status}
          </span>
        </div>

        {result.error_message && (
          <div className="mt-3 p-3 bg-danger-500/10 rounded border border-danger-500/30 text-danger-400 text-sm">
            {result.error_message}
          </div>
        )}
      </div>

      {isCompleted && (
        <>
          {/* Key Metrics */}
          <div className="grid grid-cols-4 gap-4">
            <div className="card text-center">
              <p className="text-xs text-dark-400">Total P&L</p>
              <p className={clsx(
                'text-2xl font-bold',
                result.total_pnl >= 0 ? 'text-success-400' : 'text-danger-400'
              )}>
                ${result.total_pnl.toFixed(2)}
              </p>
              <p className="text-xs text-dark-400">
                {result.total_return_pct.toFixed(2)}% return
              </p>
            </div>

            <div className="card text-center">
              <p className="text-xs text-dark-400">Win Rate</p>
              <p className="text-2xl font-bold text-white">
                {(result.win_rate * 100).toFixed(1)}%
              </p>
              <p className="text-xs text-dark-400">
                {result.winning_trades}W / {result.losing_trades}L
              </p>
            </div>

            <div className="card text-center">
              <p className="text-xs text-dark-400">Profit Factor</p>
              <p className="text-2xl font-bold text-primary-400">
                {result.profit_factor === Infinity ? '∞' : result.profit_factor.toFixed(2)}
              </p>
            </div>

            <div className="card text-center">
              <p className="text-xs text-dark-400">Max Drawdown</p>
              <p className="text-2xl font-bold text-danger-400">
                -{result.max_drawdown_pct.toFixed(2)}%
              </p>
              <p className="text-xs text-dark-400">
                ${result.max_drawdown.toFixed(2)}
              </p>
            </div>
          </div>

          {/* Equity Curve */}
          {result.equity_curve?.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Equity Curve</h3>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={result.equity_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                    <XAxis 
                      dataKey="date" 
                      stroke="#64748b"
                      tick={{ fill: '#64748b', fontSize: 10 }}
                      tickFormatter={(value) => format(new Date(value), 'MMM dd')}
                    />
                    <YAxis 
                      stroke="#64748b"
                      tick={{ fill: '#64748b', fontSize: 10 }}
                      tickFormatter={(value) => `$${(value / 1000).toFixed(0)}k`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#1e293b',
                        border: '1px solid #334155',
                        borderRadius: '8px',
                      }}
                      labelStyle={{ color: '#94a3b8' }}
                    />
                    <ReferenceLine y={100000} stroke="#64748b" strokeDasharray="3 3" />
                    <Line 
                      type="monotone" 
                      dataKey="equity" 
                      stroke="#0ea5e9" 
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Additional Metrics */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Detailed Metrics</h3>
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div>
                <p className="text-xs text-dark-400">Total Trades</p>
                <p className="text-lg font-mono text-white">{result.total_trades}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Avg Winner</p>
                <p className="text-lg font-mono text-success-400">${result.avg_winner.toFixed(2)}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Avg Loser</p>
                <p className="text-lg font-mono text-danger-400">${result.avg_loser.toFixed(2)}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Expectancy</p>
                <p className={clsx(
                  'text-lg font-mono',
                  result.expectancy >= 0 ? 'text-success-400' : 'text-danger-400'
                )}>
                  ${result.expectancy.toFixed(2)}
                </p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Sharpe Ratio</p>
                <p className="text-lg font-mono text-white">{result.sharpe_ratio.toFixed(2)}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Sortino Ratio</p>
                <p className="text-lg font-mono text-white">{result.sortino_ratio.toFixed(2)}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Calmar Ratio</p>
                <p className="text-lg font-mono text-white">{result.calmar_ratio.toFixed(2)}</p>
              </div>
              <div>
                <p className="text-xs text-dark-400">Avg Hold Time</p>
                <p className="text-lg font-mono text-white">{result.avg_hold_time_minutes.toFixed(0)} min</p>
              </div>
            </div>
          </div>

          {/* Monthly Returns */}
          {Object.keys(result.monthly_returns || {}).length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Monthly Returns</h3>
              </div>
              <div className="grid grid-cols-6 gap-2">
                {Object.entries(result.monthly_returns).map(([month, pnl]: [string, any]) => (
                  <div 
                    key={month}
                    className={clsx(
                      'p-2 rounded text-center',
                      pnl >= 0 ? 'bg-success-500/20' : 'bg-danger-500/20'
                    )}
                  >
                    <p className="text-xs text-dark-400">{month}</p>
                    <p className={clsx(
                      'font-mono text-sm',
                      pnl >= 0 ? 'text-success-400' : 'text-danger-400'
                    )}>
                      ${pnl.toFixed(0)}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// Main Backtest Page
export default function Backtest() {
  const [selectedResult, setSelectedResult] = useState<any>(null)

  // Fetch existing backtests
  const { data: backtestsData, refetch } = useQuery({
    queryKey: ['backtests'],
    queryFn: () => backtestApi.list({ limit: 20 }),
  })

  // Run backtest mutation
  const runMutation = useMutation({
    mutationFn: (params: any) => backtestApi.run(params),
    onSuccess: (response) => {
      setSelectedResult(response.data)
      toast.success('Backtest started!')
      // Poll for completion
      const pollInterval = setInterval(async () => {
        try {
          const result = await backtestApi.getById(response.data.id)
          setSelectedResult(result.data)
          if (result.data.status === 'completed' || result.data.status === 'failed') {
            clearInterval(pollInterval)
            refetch()
          }
        } catch {
          clearInterval(pollInterval)
        }
      }, 2000)
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.detail || 'Failed to run backtest')
    },
  })

  // Delete backtest mutation
  const deleteMutation = useMutation({
    mutationFn: (id: string) => backtestApi.delete(id),
    onSuccess: () => {
      toast.success('Backtest deleted')
      refetch()
      if (selectedResult?.id === deleteMutation.variables) {
        setSelectedResult(null)
      }
    },
  })

  const backtests = backtestsData?.data || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">Backtest</h1>
        <p className="text-dark-400 mt-1">Test strategies against historical data</p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Left: Form & History */}
        <div className="space-y-4">
          <BacktestForm 
            onSubmit={(data) => runMutation.mutate(data)} 
            isLoading={runMutation.isPending}
          />

          {/* Backtest History */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">History</h3>
            </div>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {backtests.length === 0 ? (
                <p className="text-dark-400 text-sm text-center py-4">No backtests yet</p>
              ) : (
                backtests.map((bt: any) => (
                  <div 
                    key={bt.id}
                    className={clsx(
                      'p-3 rounded-lg cursor-pointer transition-colors',
                      selectedResult?.id === bt.id 
                        ? 'bg-primary-500/20 border border-primary-500/30'
                        : 'bg-dark-800 hover:bg-dark-700'
                    )}
                    onClick={() => setSelectedResult(bt)}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium text-white">{bt.strategy_name}</span>
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          deleteMutation.mutate(bt.id)
                        }}
                        className="p-1 text-dark-400 hover:text-danger-400"
                      >
                        <TrashIcon className="w-4 h-4" />
                      </button>
                    </div>
                    <div className="flex items-center justify-between mt-1">
                      <span className="text-xs text-dark-400">{bt.start_date}</span>
                      <span className={clsx(
                        'badge text-xs',
                        bt.status === 'completed' ? 'badge-success' :
                        bt.status === 'running' ? 'badge-warning' :
                        bt.status === 'failed' ? 'badge-danger' : 'badge-neutral'
                      )}>
                        {bt.status}
                      </span>
                    </div>
                    {bt.status === 'completed' && (
                      <div className="mt-1">
                        <span className={clsx(
                          'text-sm font-mono',
                          bt.total_pnl >= 0 ? 'profit' : 'loss'
                        )}>
                          ${bt.total_pnl?.toFixed(2)}
                        </span>
                        <span className="text-xs text-dark-400 ml-2">
                          {(bt.win_rate * 100)?.toFixed(0)}% WR
                        </span>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right: Results */}
        <div className="col-span-2">
          {selectedResult ? (
            <BacktestResults result={selectedResult} />
          ) : (
            <div className="card h-full flex items-center justify-center">
              <div className="text-center">
                <ChartBarIcon className="w-16 h-16 mx-auto mb-4 text-dark-600" />
                <h3 className="text-lg font-medium text-white mb-2">No Backtest Selected</h3>
                <p className="text-dark-400">
                  Run a new backtest or select one from history to view results
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
