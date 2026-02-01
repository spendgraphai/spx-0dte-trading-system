import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Switch } from '@headlessui/react'
import { 
  Cog6ToothIcon,
  BoltIcon,
  BellIcon,
  ShieldCheckIcon,
  ClockIcon,
  SparklesIcon,
  ArrowDownTrayIcon,
  ArrowUpTrayIcon
} from '@heroicons/react/24/outline'
import { settingsApi } from '../services/api'
import clsx from 'clsx'
import toast from 'react-hot-toast'

// Toggle Switch Component
function ToggleSwitch({ 
  enabled, 
  onChange, 
  label,
  description 
}: { 
  enabled: boolean
  onChange: (enabled: boolean) => void
  label: string
  description?: string
}) {
  return (
    <div className="flex items-center justify-between py-3">
      <div>
        <p className="text-white font-medium">{label}</p>
        {description && <p className="text-sm text-dark-400">{description}</p>}
      </div>
      <Switch
        checked={enabled}
        onChange={onChange}
        className={clsx(
          'relative inline-flex h-6 w-11 items-center rounded-full transition-colors',
          enabled ? 'bg-primary-600' : 'bg-dark-600'
        )}
      >
        <span
          className={clsx(
            'inline-block h-4 w-4 transform rounded-full bg-white transition-transform',
            enabled ? 'translate-x-6' : 'translate-x-1'
          )}
        />
      </Switch>
    </div>
  )
}

// Settings Section Component
function SettingsSection({ 
  title, 
  icon: Icon, 
  children 
}: { 
  title: string
  icon: React.ElementType
  children: React.ReactNode
}) {
  return (
    <div className="card">
      <div className="card-header">
        <div className="flex items-center gap-2">
          <Icon className="w-5 h-5 text-primary-400" />
          <h3 className="card-title">{title}</h3>
        </div>
      </div>
      <div className="divide-y divide-dark-700">
        {children}
      </div>
    </div>
  )
}

// Main Settings Page
export default function Settings() {
  const queryClient = useQueryClient()
  const [exportLoading, setExportLoading] = useState(false)

  // Fetch all settings
  const { data: allSettings, isLoading } = useQuery({
    queryKey: ['settings'],
    queryFn: () => settingsApi.getAll(),
  })

  // Fetch system status
  const { data: statusData } = useQuery({
    queryKey: ['system-status'],
    queryFn: () => settingsApi.getStatus(),
    refetchInterval: 10000,
  })

  // Update trading settings
  const updateTradingMutation = useMutation({
    mutationFn: (settings: any) => settingsApi.updateTrading(settings),
    onSuccess: () => {
      toast.success('Trading settings updated')
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })

  // Update AI settings
  const updateAIMutation = useMutation({
    mutationFn: (settings: any) => settingsApi.updateAI(settings),
    onSuccess: () => {
      toast.success('AI settings updated')
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })

  // Toggle strategy
  const toggleStrategyMutation = useMutation({
    mutationFn: (name: string) => settingsApi.toggleStrategy(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })

  // Reset settings
  const resetMutation = useMutation({
    mutationFn: () => settingsApi.reset(),
    onSuccess: () => {
      toast.success('Settings reset to defaults')
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })

  const settings = allSettings?.data || {}
  const status = statusData?.data || {}
  const tradingSettings = settings.trading || {}
  const aiSettings = settings.ai || {}
  const strategies = settings.strategies || {}

  const handleExport = async () => {
    setExportLoading(true)
    try {
      const response = await settingsApi.export()
      const dataStr = JSON.stringify(response.data, null, 2)
      const blob = new Blob([dataStr], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `trading-settings-${new Date().toISOString().split('T')[0]}.json`
      a.click()
      URL.revokeObjectURL(url)
      toast.success('Settings exported')
    } catch {
      toast.error('Failed to export settings')
    } finally {
      setExportLoading(false)
    }
  }

  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    try {
      const text = await file.text()
      const data = JSON.parse(text)
      await settingsApi.import(data.settings || data)
      toast.success('Settings imported')
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    } catch {
      toast.error('Failed to import settings')
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="card animate-pulse">
            <div className="h-48 bg-dark-700 rounded" />
          </div>
        ))}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Settings</h1>
          <p className="text-dark-400 mt-1">Configure your trading system</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleExport}
            disabled={exportLoading}
            className="btn-secondary flex items-center gap-2"
          >
            <ArrowDownTrayIcon className="w-4 h-4" />
            Export
          </button>
          <label className="btn-secondary flex items-center gap-2 cursor-pointer">
            <ArrowUpTrayIcon className="w-4 h-4" />
            Import
            <input
              type="file"
              accept=".json"
              onChange={handleImport}
              className="hidden"
            />
          </label>
        </div>
      </div>

      {/* System Status */}
      <div className="card bg-gradient-to-r from-primary-500/10 to-primary-600/10 border-primary-500/30">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className={clsx(
              'w-3 h-3 rounded-full',
              status.trading_enabled ? 'bg-success-500 pulse-live' : 'bg-danger-500'
            )} />
            <div>
              <p className="text-white font-medium">
                System Status: {status.trading_enabled ? 'Active' : 'Stopped'}
              </p>
              <p className="text-sm text-dark-400">
                {status.simulation_mode ? 'Simulation Mode' : 'Live Trading'} • 
                {status.active_strategies?.length || 0} strategies active
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-dark-400">
              TradeStation: {status.tradestation_connected ? '✓ Connected' : '✗ Not Connected'}
            </span>
            <span className="text-sm text-dark-400">
              OpenAI: {status.openai_configured ? '✓ Configured' : '✗ Not Configured'}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Trading Settings */}
        <SettingsSection title="Trading Settings" icon={Cog6ToothIcon}>
          <ToggleSwitch
            enabled={tradingSettings.enabled}
            onChange={(enabled) => updateTradingMutation.mutate({ enabled })}
            label="Enable Trading"
            description="Allow the system to execute trades"
          />
          <ToggleSwitch
            enabled={tradingSettings.simulation_mode}
            onChange={(enabled) => updateTradingMutation.mutate({ simulation_mode: enabled })}
            label="Simulation Mode"
            description="Paper trade without real money"
          />
          
          <div className="py-3">
            <label className="label">Max Daily Loss</label>
            <div className="flex items-center gap-2">
              <span className="text-dark-400">$</span>
              <input
                type="number"
                value={tradingSettings.max_daily_loss || 2000}
                onChange={(e) => updateTradingMutation.mutate({ max_daily_loss: parseInt(e.target.value) })}
                className="input w-32"
                min={100}
                step={100}
              />
            </div>
          </div>

          <div className="py-3">
            <label className="label">Max Concurrent Positions</label>
            <input
              type="number"
              value={tradingSettings.max_positions || 5}
              onChange={(e) => updateTradingMutation.mutate({ max_positions: parseInt(e.target.value) })}
              className="input w-32"
              min={1}
              max={20}
            />
          </div>

          <div className="py-3">
            <label className="label">Default Quantity</label>
            <input
              type="number"
              value={tradingSettings.default_quantity || 1}
              onChange={(e) => updateTradingMutation.mutate({ default_quantity: parseInt(e.target.value) })}
              className="input w-32"
              min={1}
              max={100}
            />
          </div>
        </SettingsSection>

        {/* AI Agent Settings */}
        <SettingsSection title="AI Agent" icon={SparklesIcon}>
          <ToggleSwitch
            enabled={aiSettings.enabled}
            onChange={(enabled) => updateAIMutation.mutate({ enabled })}
            label="Enable AI Agent"
            description="Use GPT-4 for trade decisions"
          />
          <ToggleSwitch
            enabled={aiSettings.auto_execute}
            onChange={(enabled) => updateAIMutation.mutate({ auto_execute: enabled })}
            label="Auto Execute"
            description="Automatically execute AI recommendations"
          />
          
          <div className="py-3">
            <label className="label">Confidence Threshold</label>
            <div className="flex items-center gap-3">
              <input
                type="range"
                value={aiSettings.confidence_threshold || 0.7}
                onChange={(e) => updateAIMutation.mutate({ confidence_threshold: parseFloat(e.target.value) })}
                className="flex-1"
                min={0.5}
                max={0.99}
                step={0.01}
              />
              <span className="text-white font-mono w-12">
                {((aiSettings.confidence_threshold || 0.7) * 100).toFixed(0)}%
              </span>
            </div>
          </div>

          <div className="py-3">
            <label className="label">Max Auto Trades Per Day</label>
            <input
              type="number"
              value={aiSettings.max_auto_trades_per_day || 5}
              onChange={(e) => updateAIMutation.mutate({ max_auto_trades_per_day: parseInt(e.target.value) })}
              className="input w-32"
              min={1}
              max={20}
            />
          </div>
        </SettingsSection>

        {/* Strategy Settings */}
        <SettingsSection title="Strategies" icon={BoltIcon}>
          {Object.entries(strategies).map(([name, config]: [string, any]) => (
            <div key={name} className="py-3 flex items-center justify-between">
              <div>
                <p className="text-white font-medium">{name.replace(/_/g, ' ')}</p>
                <p className="text-xs text-dark-400">
                  {config.min_credit ? `Min Credit: $${config.min_credit}` : ''}
                  {config.wing_width ? ` • Wing: ${config.wing_width} pts` : ''}
                </p>
              </div>
              <Switch
                checked={config.enabled !== false}
                onChange={() => toggleStrategyMutation.mutate(name)}
                className={clsx(
                  'relative inline-flex h-6 w-11 items-center rounded-full transition-colors',
                  config.enabled !== false ? 'bg-primary-600' : 'bg-dark-600'
                )}
              >
                <span
                  className={clsx(
                    'inline-block h-4 w-4 transform rounded-full bg-white transition-transform',
                    config.enabled !== false ? 'translate-x-6' : 'translate-x-1'
                  )}
                />
              </Switch>
            </div>
          ))}
        </SettingsSection>

        {/* Risk Settings */}
        <SettingsSection title="Risk Management" icon={ShieldCheckIcon}>
          <div className="py-3">
            <label className="label">Stop Loss Multiplier</label>
            <p className="text-xs text-dark-400 mb-2">Exit at X times the received credit</p>
            <input
              type="number"
              value={tradingSettings.stop_loss_multiplier || 1.5}
              onChange={(e) => updateTradingMutation.mutate({ stop_loss_multiplier: parseFloat(e.target.value) })}
              className="input w-32"
              min={0.5}
              max={5}
              step={0.1}
            />
          </div>

          <div className="py-3">
            <label className="label">Take Profit Percentage</label>
            <p className="text-xs text-dark-400 mb-2">Close at X% of max profit</p>
            <div className="flex items-center gap-2">
              <input
                type="number"
                value={(tradingSettings.take_profit_pct || 0.5) * 100}
                onChange={(e) => updateTradingMutation.mutate({ take_profit_pct: parseFloat(e.target.value) / 100 })}
                className="input w-32"
                min={10}
                max={100}
                step={5}
              />
              <span className="text-dark-400">%</span>
            </div>
          </div>
        </SettingsSection>

        {/* Time Rules */}
        <SettingsSection title="Time Rules" icon={ClockIcon}>
          <div className="py-3 grid grid-cols-2 gap-4">
            <div>
              <label className="label">Entry Start</label>
              <input
                type="time"
                defaultValue={settings.time_rules?.entry_start || '09:45'}
                className="input"
              />
            </div>
            <div>
              <label className="label">Entry End</label>
              <input
                type="time"
                defaultValue={settings.time_rules?.entry_end || '14:30'}
                className="input"
              />
            </div>
            <div>
              <label className="label">No New After</label>
              <input
                type="time"
                defaultValue={settings.time_rules?.no_new_positions_after || '15:00'}
                className="input"
              />
            </div>
            <div>
              <label className="label">Close All By</label>
              <input
                type="time"
                defaultValue={settings.time_rules?.close_all_by || '15:50'}
                className="input"
              />
            </div>
          </div>
        </SettingsSection>

        {/* Notifications */}
        <SettingsSection title="Notifications" icon={BellIcon}>
          <ToggleSwitch
            enabled={settings.notifications?.discord_enabled || false}
            onChange={() => {}}
            label="Discord"
            description="Send alerts to Discord channel"
          />
          <ToggleSwitch
            enabled={settings.notifications?.slack_enabled || false}
            onChange={() => {}}
            label="Slack"
            description="Send alerts to Slack channel"
          />
          <ToggleSwitch
            enabled={settings.notifications?.email_enabled || false}
            onChange={() => {}}
            label="Email"
            description="Send alerts via email"
          />
          <ToggleSwitch
            enabled={settings.notifications?.sms_enabled || false}
            onChange={() => {}}
            label="SMS"
            description="Send alerts via SMS (Twilio)"
          />
        </SettingsSection>
      </div>

      {/* Reset Button */}
      <div className="flex justify-end">
        <button
          onClick={() => {
            if (confirm('Are you sure you want to reset all settings to defaults?')) {
              resetMutation.mutate()
            }
          }}
          className="btn-danger"
        >
          Reset to Defaults
        </button>
      </div>
    </div>
  )
}
