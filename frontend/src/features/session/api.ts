import { api } from "@/shared/api/http"

// ============================================================
// ОПЦИИ ВЫБОРА СЕССИИ (Sprint 6.4)
// ============================================================

export interface LevelOption {
  id: number
  code: string
  name: string
  remaining_new_words: number
}

export interface CategoryGroup {
  key: string
  name: string
  words_count: number
  category_ids: number[]
}

export interface SessionOptions {
  levels: LevelOption[]
  categories: CategoryGroup[]
  default_level_id: number | null
  expansion_policy: string
  default_session_size: number
}

export interface CreateSessionRequest {
  level_id: number
  category_ids: number[] | null
  size: number
}

export interface ExpansionInfo {
  main_level_remaining: number
  expansion_level_id: number
  expansion_count: number
}

export interface SessionCreated {
  id: number
  type: string
  word_ids: number[]
  total_words: number
  expansion_info: ExpansionInfo | null
}

// ============================================================
// КАРТОЧКИ СЛОВ (Sprint 6.5)
// ============================================================

export interface WordExample {
  id: number
  sentence: string
  translation: string | null
  audio_url: string | null
  video_clip_id: string | null
  sort_order: number
}

export interface WordCard {
  id: number
  word: string
  part_of_speech: string
  transcription: string | null
  description: string | null
  image_url: string | null
  audio_dict_url: string | null

  level_id: number
  level_code: string
  level_name: string

  category_id: number | null
  category_name: string | null

  examples: WordExample[]
}

// ============================================================
// ТЕСТ СЕССИИ (Sprint 6.6)
// ============================================================

export interface TestQuestion {
  question_id: string
  word_id: number
  test_type: string
  prompt: string
  stimulus_media: string | null
  options: string[] | null
  correct_answer?: string | null
  input_mode: boolean
  example_sentence: string | null
}

export interface CheckAnswerResponse {
  question_id: string
  is_correct: boolean
  correct_answer: string
  is_typo: boolean
}

export interface GenerateTestResponse {
  questions: TestQuestion[]
  total_questions: number
}

export interface AnswerSubmission {
  question_id: string
  word_id: number
  user_answer: string
  is_correct: boolean
}

export interface WordResult {
  word_id: number
  word: string
  success: boolean
  is_difficult: boolean
  needs_relearning: boolean
}

export interface SubmitTestResponse {
  total_words: number
  successful_words: number
  failed_words: number
  word_results: WordResult[]
  next_review_in_minutes: number
}

export interface ReviewQueueItem {
  word_id: number
  word: string
  stage: number
  next_review_at: string
  is_overdue: boolean
}

export interface ReviewQueue {
  total_due: number
  overdue_count: number
  words: ReviewQueueItem[]
}

// ============================================================
// API-МЕТОДЫ (всё в одном объекте)
// ============================================================

export const sessionApi = {
  // --- Sprint 6.4: выбор сессии ---
  getOptions: async (): Promise<SessionOptions> =>
    (await api.get("/sessions/options")).data,

  createSession: async (req: CreateSessionRequest): Promise<SessionCreated> =>
    (await api.post("/sessions", req)).data,

  // --- Sprint 6.5: карточки изучения ---
  getSessionWords: async (sessionId: number): Promise<WordCard[]> =>
    (await api.get(`/sessions/${sessionId}/words`)).data,

  markWordKnown: async (sessionId: number, wordId: number): Promise<void> => {
    await api.post(`/sessions/${sessionId}/words/${wordId}/known`)
  },

  // --- Sprint 6.6: тест сессии ---
  generateTest: async (
    sessionId: number,
    knownWordIds: number[] = []
  ): Promise<GenerateTestResponse> =>
    (await api.post(`/sessions/${sessionId}/test`, { known_word_ids: knownWordIds })).data,

  /** Серверная проверка одного ответа (ТЗ п.2, п.7): клиенту не отдаётся правильный ответ в /test */
  checkAnswer: async (
    sessionId: number,
    questionId: string,
    userAnswer: string
  ): Promise<CheckAnswerResponse> =>
    (
      await api.post(`/sessions/${sessionId}/check-answer`, {
        session_id: sessionId,
        question_id: questionId,
        user_answer: userAnswer,
      })
    ).data,

  submitTest: async (
    sessionId: number,
    answers: AnswerSubmission[],
    knownWordIds: number[] = []
  ): Promise<SubmitTestResponse> =>
    (
      await api.post(`/sessions/${sessionId}/submit-test`, {
        answers,
        known_word_ids: knownWordIds,
      })
    ).data,

  // --- Sprint 6.6: ре-обучение ---
  createRelearnSession: async (
    sessionId: number,
    wordIds: number[]
  ): Promise<SessionCreated> =>
    (await api.post(`/sessions/${sessionId}/relearn`, { word_ids: wordIds })).data,

  // --- Sprint 6.7: повторения ---
  generateReviewQuestions: async (sessionId: number): Promise<GenerateTestResponse> =>
    (await api.post(`/sessions/${sessionId}/review-questions`)).data,

  submitReviewAnswer: async (
    sessionId: number,
    answer: AnswerSubmission
  ): Promise<{
    word_id: number
    word: string
    is_correct: boolean
    new_stage: number
    next_review_at: string
    is_difficult: boolean
  }> => (await api.post(`/sessions/${sessionId}/review-answer`, answer)).data,
}