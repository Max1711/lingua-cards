import { api } from "@/shared/api/http"
import { UserOut } from "@/features/auth/api"

export const onboardingApi = {
  saveSettings: async (payload: {
    main_level_code: string
    session_size: number
    push_notifications: boolean
    email_notifications: boolean
  }): Promise<UserOut> => (await api.patch("/users/me/settings", payload)).data,
}