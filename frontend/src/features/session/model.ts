import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { sessionApi, CreateSessionRequest, AnswerSubmission } from "./api"

// ============================================================
// SPRINT 6.4: Выбор сессии
// ============================================================

export function useSessionOptions() {
  return useQuery({
    queryKey: ["session-options"],
    queryFn: sessionApi.getOptions,
  })
}

export function useCreateSession() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (req: CreateSessionRequest) => sessionApi.createSession(req),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["session-options"] })
      queryClient.invalidateQueries({ queryKey: ["stats"] })
    },
  })
}

// ============================================================
// SPRINT 6.5: Карточки изучения
// ============================================================

export function useSessionWords(sessionId: number | null) {
  return useQuery({
    queryKey: ["session-words", sessionId],
    queryFn: () => sessionApi.getSessionWords(sessionId!),
    enabled: sessionId !== null,
  })
}

export function useMarkWordKnown() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ sessionId, wordId }: { sessionId: number; wordId: number }) =>
      sessionApi.markWordKnown(sessionId, wordId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["stats"] })
      queryClient.invalidateQueries({ queryKey: ["review-queue"] })
      queryClient.invalidateQueries({ queryKey: ["session-options"] })
    },
  })
}

// ============================================================
// SPRINT 6.6: Тест сессии
// ============================================================

export function useSessionTest(sessionId: number | null, knownWordIds: number[] = []) {
  return useQuery({
    queryKey: ["session-test", sessionId, knownWordIds],
    queryFn: () => sessionApi.generateTest(sessionId!, knownWordIds),
    enabled: sessionId !== null,
    staleTime: 5 * 60 * 1000, // 5 минут
  })
}

export function useGenerateTest() {
  return useMutation({
    mutationFn: ({ sessionId, knownWordIds }: { sessionId: number; knownWordIds: number[] }) =>
      sessionApi.generateTest(sessionId, knownWordIds),
  })
}

export function useSubmitTest() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      sessionId,
      answers,
      knownWordIds,
    }: {
      sessionId: number
      answers: AnswerSubmission[]
      knownWordIds: number[]
    }) => sessionApi.submitTest(sessionId, answers, knownWordIds),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["stats"] })
      queryClient.invalidateQueries({ queryKey: ["review-queue"] })
      queryClient.invalidateQueries({ queryKey: ["session-options"] })
    },
  })
}

export function useCreateRelearnSession() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ sessionId, wordIds }: { sessionId: number; wordIds: number[] }) =>
      sessionApi.createRelearnSession(sessionId, wordIds),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["stats"] })
      queryClient.invalidateQueries({ queryKey: ["review-queue"] })
    },
  })
}

export function useReviewQueue() {
  return useQuery({
    queryKey: ["review-queue"],
    queryFn: sessionApi.getReviewQueue,
    refetchInterval: 60 * 1000, // обновляем каждую минуту
  })
}

export function useCreateReviewSession() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => sessionApi.createReviewSession(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["review-queue"] })
      queryClient.invalidateQueries({ queryKey: ["stats"] })
    },
  })
}

export function useReviewQuestions(sessionId: number | null) {
  return useQuery({
    queryKey: ["review-questions", sessionId],
    queryFn: () => sessionApi.generateReviewQuestions(sessionId!),
    enabled: sessionId !== null,
    staleTime: 5 * 60 * 1000,
  })
}

export function useSubmitReviewAnswer() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ sessionId, answer }: { sessionId: number; answer: AnswerSubmission }) =>
      sessionApi.submitReviewAnswer(sessionId, answer),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["review-queue"] })
      queryClient.invalidateQueries({ queryKey: ["stats"] })
    },
  })
}