import { api } from "@/shared/api/http"

export interface LevelProgress {
  level_code: string
  total_words: number
  started_count: number
  learned_count: number
  started_percent: number
  learned_percent: number
}

export interface Stats {
  total_words_in_progress: number
  learned_count: number
  difficult_count: number
  new_count: number
  current_streak: number
  longest_streak: number
  total_active_days: number
  overall_accuracy_percent: number
  level_progress: LevelProgress | null
}

export interface ReviewQueue {
  due_count: number
  overdue_count: number
  preview_word_ids: number[]
  has_more: boolean
  monthly_review_count: number
}

export const dashboardApi = {
  getStats: async (): Promise<Stats> => (await api.get("/stats")).data,
  getReviewQueue: async (): Promise<ReviewQueue> =>
    (await api.get("/sessions/review-queue")).data,
}