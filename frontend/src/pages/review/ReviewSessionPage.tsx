import { useState } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { X, CheckCircle, XCircle, BookOpen, Loader2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Dialog, DialogContent, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import { useReviewQuestions, useSubmitReviewAnswer } from "@/features/session/model"
import { useSessionWords } from "@/features/session/model"
import { TestQuestion as TestQuestionComponent } from "@/pages/session/components/TestQuestion"
import { WordCard } from "@/pages/session/components/WordCard"
import { AnswerSubmission } from "@/features/session/api"

export function ReviewSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const numericSessionId = sessionId ? Number(sessionId) : null

  const questionsQuery = useReviewQuestions(numericSessionId)
  const submitAnswer = useSubmitReviewAnswer()
  const wordsQuery = useSessionWords(numericSessionId)

  const [currentIndex, setCurrentIndex] = useState(0)
  const [showCardOverlay, setShowCardOverlay] = useState(false)
  const [currentWordId, setCurrentWordId] = useState<number | null>(null)
  const [showExitDialog, setShowExitDialog] = useState(false)
  const [stats, setStats] = useState({ correct: 0, wrong: 0 })

  if (!numericSessionId) {
    return <div className="p-4">Некорректный ID сессии</div>
  }

  if (questionsQuery.isLoading) {
    return (
      <div className="space-y-4 p-4">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-[600px] w-full" />
      </div>
    )
  }

  if (questionsQuery.isError || !questionsQuery.data) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p className="text-lg font-medium">Не удалось загрузить вопросы</p>
        <Button onClick={() => navigate("/dashboard")} className="min-h-[44px]">
          На главную
        </Button>
      </div>
    )
  }

  const questions = questionsQuery.data.questions
  const totalQuestions = questions.length

  if (totalQuestions === 0) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <CheckCircle className="h-16 w-16 text-green-600" />
        <h2 className="text-2xl font-bold">Все повторения выполнены! 🎉</h2>
        <p className="text-muted-foreground">Возвращайся позже</p>
        <Button
          size="lg"
          className="min-h-[48px]"
          onClick={() => navigate("/dashboard")}
        >
          На главную
        </Button>
      </div>
    )
  }

  const currentQuestion = questions[currentIndex]
  const progress = ((currentIndex + 1) / totalQuestions) * 100
  const isLast = currentIndex === totalQuestions - 1

  const handleAnswer = async (userAnswer: string, isCorrect: boolean) => {
    if (!currentQuestion) return

    const answer: AnswerSubmission = {
      question_id: currentQuestion.question_id,
      word_id: currentQuestion.word_id,
      user_answer: userAnswer,
      is_correct: isCorrect,
    }

    try {
      await submitAnswer.mutateAsync({
        sessionId: numericSessionId,
        answer,
      })

      setStats((prev) => ({
        correct: prev.correct + (isCorrect ? 1 : 0),
        wrong: prev.wrong + (isCorrect ? 0 : 1),
      }))

      if (!isCorrect) {
        setCurrentWordId(currentQuestion.word_id)
      }
    } catch (err) {
      toast.error("Не удалось сохранить ответ")
    }
  }

  const handleNext = () => {
    if (isLast) {
      // Переход к итоговому экрану
      navigate(`/session/${numericSessionId}/review-results`, {
        state: { stats, totalQuestions },
      })
    } else {
      setCurrentIndex(currentIndex + 1)
      setCurrentWordId(null)
      setShowCardOverlay(false)
    }
  }

  const currentWord = wordsQuery.data?.find((w) => w.id === currentWordId)

  return (
    <div className="flex min-h-screen flex-col">
      {/* Верхняя панель */}
      <div className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowExitDialog(true)}
            className="h-10 w-10"
          >
            <X className="h-5 w-5" />
          </Button>
          <div className="flex-1 space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium">
                {currentIndex + 1} / {totalQuestions}
              </span>
              <span className="text-muted-foreground">Повторение</span>
            </div>
            <Progress value={progress} className="h-2" />
          </div>
        </div>
      </div>

      {/* Вопрос */}
      <div className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">
        {currentQuestion && (
          <TestQuestionComponent
            key={currentQuestion.question_id}
            question={currentQuestion}
            onSubmit={handleAnswer}
            onNext={handleNext}
            isLast={isLast}
          />
        )}

        {/* Кнопка "Посмотреть карточку" при ошибке */}
        {currentWordId && !showCardOverlay && (
          <Button
            variant="outline"
            className="mt-4 w-full min-h-[44px]"
            onClick={() => setShowCardOverlay(true)}
          >
            <BookOpen className="mr-2 h-4 w-4" />
            Посмотреть карточку
          </Button>
        )}
      </div>

      {/* Оверлей с карточкой */}
      {showCardOverlay && currentWord && (
        <Dialog open={showCardOverlay} onOpenChange={setShowCardOverlay}>
          <DialogContent className="max-h-[90vh] overflow-y-auto max-w-3xl">
            <DialogHeader>
              <DialogTitle>Карточка слова</DialogTitle>
            </DialogHeader>
            <WordCard word={currentWord} />
          </DialogContent>
        </Dialog>
      )}

      {/* Модалка выхода */}
      <Dialog open={showExitDialog} onOpenChange={setShowExitDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Выйти из повторения?</DialogTitle>
          </DialogHeader>
          <div className="flex gap-2">
            <Button variant="outline" className="flex-1" onClick={() => setShowExitDialog(false)}>
              Продолжить
            </Button>
            <Button className="flex-1" onClick={() => navigate("/dashboard")}>
              Выйти
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}