import { api } from "@/shared/api/http"

export interface UserOut {
  id: number
  email: string
  role: string
  is_verified: boolean
  main_level_id: number | null
  expansion_policy: string
  settings: Record<string, unknown>
  created_at: string
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type?: string
}

export interface RegisterResponse {
  message: string
  debug_verify_link?: string
  debug_token?: string
}

export const authApi = {
  login: async (email: string, password: string): Promise<TokenPair> =>
    (await api.post("/auth/login", { email, password })).data,

  register: async (payload: {
    email: string
    password: string
    password_confirm: string
    accept_terms: boolean
    email_notifications: boolean
  }): Promise<RegisterResponse> =>
    (await api.post("/auth/register", payload)).data,

  verifyEmail: async (token: string): Promise<TokenPair> =>
    (await api.post("/auth/verify-email", { token })).data,

  me: async (): Promise<UserOut> => (await api.get("/auth/me")).data,
}