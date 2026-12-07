import { api } from "@/shared/api/http"

export interface LevelProgress {
  level_code: string
  started_percent: number
  learned_percent: number
}

export interface Stats {
  streak_days: number
  level_progress: LevelProgress | null
  new_count: number
  learning_count: number
  learned_count: number
  known_count: number
  difficult_count: number
}

export const statsApi = {
  getStats: async (): Promise<Stats> => (await api.get("/stats")).data,
}