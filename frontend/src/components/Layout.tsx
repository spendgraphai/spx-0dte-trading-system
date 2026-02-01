import { NavLink, Outlet } from 'react-router-dom'
import { 
  HomeIcon, 
  ChartBarIcon, 
  BoltIcon, 
  BeakerIcon,
  Cog6ToothIcon,
  ArrowRightOnRectangleIcon,
  SignalIcon,
  SignalSlashIcon
} from '@heroicons/react/24/outline'
import { useAuthStore } from '../stores/authStore'
import { useTradingStore } from '../stores/tradingStore'
import { useWebSocket } from '../hooks/useWebSocket'
import clsx from 'clsx'

const navigation = [
  { name: 'Dashboard', href: '/', icon: HomeIcon },
  { name: 'Positions', href: '/positions', icon: ChartBarIcon },
  { name: 'Trading', href: '/trading', icon: BoltIcon },
  { name: 'Backtest', href: '/backtest', icon: BeakerIcon },
  { name: 'Settings', href: '/settings', icon: Cog6ToothIcon },
]

export default function Layout() {
  const logout = useAuthStore((state) => state.logout)
  const wsConnected = useTradingStore((state) => state.wsConnected)
  const marketSnapshot = useTradingStore((state) => state.marketSnapshot)
  const dailyPnL = useTradingStore((state) => state.dailyPnL)
  
  // Initialize WebSocket connection
  useWebSocket()

  return (
    <div className="min-h-screen bg-dark-950">
      {/* Top Header */}
      <header className="fixed top-0 left-0 right-0 h-14 bg-dark-900 border-b border-dark-700 z-50">
        <div className="flex items-center justify-between h-full px-4">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-gradient-to-br from-primary-500 to-primary-700 rounded-lg flex items-center justify-center">
              <span className="text-white font-bold text-sm">SPX</span>
            </div>
            <span className="text-lg font-semibold text-white">0DTE Trading</span>
          </div>

          {/* Market Info */}
          <div className="flex items-center gap-6">
            {/* SPX Price */}
            <div className="flex items-center gap-2">
              <span className="text-dark-400 text-sm">SPX</span>
              <span className="text-white font-mono font-medium">
                {marketSnapshot?.spx_price?.toFixed(2) || '---'}
              </span>
              {marketSnapshot?.spx_change !== undefined && (
                <span className={clsx(
                  'text-sm font-mono',
                  marketSnapshot.spx_change >= 0 ? 'profit' : 'loss'
                )}>
                  {marketSnapshot.spx_change >= 0 ? '+' : ''}{marketSnapshot.spx_change.toFixed(2)}
                  ({marketSnapshot.spx_change_pct?.toFixed(2)}%)
                </span>
              )}
            </div>

            {/* VIX */}
            <div className="flex items-center gap-2">
              <span className="text-dark-400 text-sm">VIX</span>
              <span className="text-white font-mono font-medium">
                {marketSnapshot?.vix?.toFixed(2) || '---'}
              </span>
            </div>

            {/* Daily P&L */}
            <div className="flex items-center gap-2">
              <span className="text-dark-400 text-sm">Day P&L</span>
              <span className={clsx(
                'font-mono font-medium',
                dailyPnL >= 0 ? 'profit' : 'loss'
              )}>
                ${dailyPnL >= 0 ? '+' : ''}{dailyPnL.toFixed(2)}
              </span>
            </div>

            {/* Connection Status */}
            <div className="flex items-center gap-2">
              {wsConnected ? (
                <>
                  <SignalIcon className="w-4 h-4 text-success-500" />
                  <span className="text-success-500 text-sm">Live</span>
                </>
              ) : (
                <>
                  <SignalSlashIcon className="w-4 h-4 text-danger-500" />
                  <span className="text-danger-500 text-sm">Offline</span>
                </>
              )}
            </div>

            {/* Logout */}
            <button
              onClick={logout}
              className="p-2 text-dark-400 hover:text-white transition-colors"
              title="Logout"
            >
              <ArrowRightOnRectangleIcon className="w-5 h-5" />
            </button>
          </div>
        </div>
      </header>

      {/* Sidebar */}
      <aside className="fixed left-0 top-14 bottom-0 w-64 bg-dark-900 border-r border-dark-700">
        <nav className="p-4 space-y-1">
          {navigation.map((item) => (
            <NavLink
              key={item.name}
              to={item.href}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-3 px-3 py-2 rounded-lg transition-colors',
                  isActive
                    ? 'bg-primary-600/20 text-primary-400'
                    : 'text-dark-300 hover:bg-dark-800 hover:text-white'
                )
              }
            >
              <item.icon className="w-5 h-5" />
              <span className="font-medium">{item.name}</span>
            </NavLink>
          ))}
        </nav>

        {/* AI Agent Status */}
        <div className="absolute bottom-4 left-4 right-4">
          <div className="card p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-white">AI Agent</span>
              <div className="w-2 h-2 rounded-full bg-success-500 pulse-live" />
            </div>
            <p className="text-xs text-dark-400">
              Monitoring markets for opportunities
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="ml-64 pt-14 min-h-screen">
        <div className="p-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
