import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { User, AuthTokens } from '../types'
import api from '../services/api'

interface AuthState {
  user: User | null
  tokens: AuthTokens | null
  isAuthenticated: boolean
  isLoading: boolean
  
  login: (email: string, password: string) => Promise<void>
  register: (email: string, username: string, password: string) => Promise<void>
  logout: () => void
  refreshToken: () => Promise<void>
  setTokens: (tokens: AuthTokens) => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      tokens: null,
      isAuthenticated: false,
      isLoading: false,

      login: async (email: string, password: string) => {
        set({ isLoading: true })
        try {
          const formData = new FormData()
          formData.append('username', email)
          formData.append('password', password)
          
          const response = await api.post('/api/auth/login', formData, {
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
          })
          
          const tokens: AuthTokens = response.data
          set({ 
            tokens, 
            isAuthenticated: true,
            user: { id: 0, email, username: email, is_active: true }
          })
          
          // Set default auth header
          api.defaults.headers.common['Authorization'] = `Bearer ${tokens.access_token}`
        } catch (error) {
          set({ isAuthenticated: false, tokens: null, user: null })
          throw error
        } finally {
          set({ isLoading: false })
        }
      },

      register: async (email: string, username: string, password: string) => {
        set({ isLoading: true })
        try {
          await api.post('/api/auth/register', { email, username, password })
          // After registration, login
          await get().login(email, password)
        } catch (error) {
          throw error
        } finally {
          set({ isLoading: false })
        }
      },

      logout: () => {
        set({ user: null, tokens: null, isAuthenticated: false })
        delete api.defaults.headers.common['Authorization']
      },

      refreshToken: async () => {
        const { tokens } = get()
        if (!tokens?.refresh_token) return

        try {
          const response = await api.post('/api/auth/refresh', {
            refresh_token: tokens.refresh_token
          })
          
          const newTokens: AuthTokens = response.data
          set({ tokens: newTokens })
          api.defaults.headers.common['Authorization'] = `Bearer ${newTokens.access_token}`
        } catch {
          get().logout()
        }
      },

      setTokens: (tokens: AuthTokens) => {
        set({ tokens, isAuthenticated: true })
        api.defaults.headers.common['Authorization'] = `Bearer ${tokens.access_token}`
      },
    }),
    {
      name: 'auth-storage',
      partialize: (state) => ({ 
        tokens: state.tokens, 
        isAuthenticated: state.isAuthenticated,
        user: state.user 
      }),
    }
  )
)
