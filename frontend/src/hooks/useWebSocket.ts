import { useEffect, useRef, useCallback } from 'react'
import { useTradingStore } from '../stores/tradingStore'
import { useAuthStore } from '../stores/authStore'
import type { WSMessage } from '../types'
import toast from 'react-hot-toast'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws'

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const reconnectAttempts = useRef(0)
  const maxReconnectAttempts = 5
  
  const tokens = useAuthStore((state) => state.tokens)
  const setWsConnected = useTradingStore((state) => state.setWsConnected)
  const setMarketSnapshot = useTradingStore((state) => state.setMarketSnapshot)
  const updatePosition = useTradingStore((state) => state.updatePosition)
  const addAIDecision = useTradingStore((state) => state.addAIDecision)

  const connect = useCallback(() => {
    if (!tokens?.access_token) return
    
    try {
      const ws = new WebSocket(`${WS_URL}?token=${tokens.access_token}`)
      wsRef.current = ws

      ws.onopen = () => {
        console.log('WebSocket connected')
        setWsConnected(true)
        reconnectAttempts.current = 0
      }

      ws.onmessage = (event) => {
        try {
          const message: WSMessage = JSON.parse(event.data)
          handleMessage(message)
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error)
        }
      }

      ws.onerror = (error) => {
        console.error('WebSocket error:', error)
      }

      ws.onclose = () => {
        console.log('WebSocket disconnected')
        setWsConnected(false)
        
        // Attempt to reconnect
        if (reconnectAttempts.current < maxReconnectAttempts) {
          const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.current), 30000)
          reconnectTimeoutRef.current = setTimeout(() => {
            reconnectAttempts.current++
            connect()
          }, delay)
        }
      }
    } catch (error) {
      console.error('Failed to create WebSocket:', error)
    }
  }, [tokens, setWsConnected])

  const handleMessage = useCallback((message: WSMessage) => {
    switch (message.type) {
      case 'market_update':
        setMarketSnapshot(message.data as any)
        break
        
      case 'position_update':
        const positionData = message.data as any
        updatePosition(positionData.id, positionData)
        break
        
      case 'order_update':
        // Handle order updates
        break
        
      case 'alert':
        const alertData = message.data as any
        toast(alertData.message, {
          icon: alertData.type === 'success' ? '✅' : alertData.type === 'error' ? '❌' : 'ℹ️',
        })
        break
        
      case 'ai_decision':
        addAIDecision(message.data as any)
        break
        
      default:
        console.log('Unknown message type:', message.type)
    }
  }, [setMarketSnapshot, updatePosition, addAIDecision])

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
    }
    if (wsRef.current) {
      wsRef.current.close()
      wsRef.current = null
    }
    setWsConnected(false)
  }, [setWsConnected])

  const sendMessage = useCallback((type: string, data: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type, data }))
    }
  }, [])

  useEffect(() => {
    if (tokens?.access_token) {
      connect()
    }
    
    return () => {
      disconnect()
    }
  }, [tokens?.access_token, connect, disconnect])

  return { connect, disconnect, sendMessage, isConnected: useTradingStore((state) => state.wsConnected) }
}
