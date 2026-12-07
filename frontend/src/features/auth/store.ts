import { create } from "zustand"
import { authApi, UserOut } from "@/features/auth/api"
import { tokenStorage } from "@/shared/api/http"

interface AuthState {
  user: UserOut | null
  isAuthenticated: boolean
  isLoading: boolean
  hydrate: () => Promise<void>
  setUser: (user: UserOut) => void
  login: (email: string, password: string) => Promise<UserOut>
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,

  hydrate: async () => {
    if (!tokenStorage.getAccess()) {
      set({ isLoading: false, isAuthenticated: false })
      return
    }
    try {
      const user = await authApi.me()
      set({ user, isAuthenticated: true, isLoading: false })
    } catch {
      tokenStorage.clear()
      set({ user: null, isAuthenticated: false, isLoading: false })
    }
  },

  setUser: (user) => set({ user, isAuthenticated: true, isLoading: false }),  // ← ДОБАВЛЕНО

  login: async (email, password) => {
    set({ isLoading: true })  // ← ДОБАВЛЕНО: показываем загрузку
    const tokens = await authApi.login(email, password)
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token)
    const user = await authApi.me()
    set({ user, isAuthenticated: true, isLoading: false })  // ← ДОБАВЛЕНО isLoading: false
    return user
  },

  logout: () => {
    tokenStorage.clear()
    set({ user: null, isAuthenticated: false, isLoading: false })  // ← ДОБАВЛЕНО
  },
}))