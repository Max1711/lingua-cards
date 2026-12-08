import { useState } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { X } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { useSessionTest, useSubmitTest } from "@/features/session/model"
import { sessionApi } from "@/features/session/api"
import { TestQuestion as TestQuestionComponent } from "./components/TestQuestion"
import { AnswerSubmission } from "@/features/session/api"

export function SessionTestPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const numericSessionId = sessionId ? Number(sessionId) : null

  const testQuery = useSessionTest(numericSessionId)
  const submitTest = useSubmitTest()

  const [currentIndex, setCurrentIndex] = useState(0)
  const [answers, setAnswers] = useState<AnswerSubmission[]>([])
  const [showExitDialog, setShowExitDialog] = useState(false)

  if (!numericSessionId) {
    return <div className="p-4">Некорректный ID сессии</div>
  }

  if (testQuery.isLoading) {
    return (
      <div className="space-y-4 p-4">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-[600px] w-full" />
      </div>
    )
  }

  if (testQuery.isError || !testQuery.data) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p className="text-lg font-medium">Не удалось загрузить тест</p>
        <Button onClick={() => navigate("/dashboard")} className="min-h-[44px]">
          На главную
        </Button>
      </div>
    )
  }

  const questions = testQuery.data.questions
  const totalQuestions = questions.length

  if (totalQuestions === 0) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p className="text-lg font-medium">Нет вопросов для теста</p>
        <p className="text-sm text-muted-foreground">
          Все слова в сессии были помечены как известные
        </p>
        <Button onClick={() => navigate("/dashboard")} className="min-h-[44px]">
          На главную
        </Button>
      </div>
    )
  }

  const currentQuestion = questions[currentIndex]
  const progress = ((currentIndex + 1) / totalQuestions) * 100
  const isLast = currentIndex === totalQuestions - 1

  const handleCheckAnswer = async (answer: string) => {
    if (!currentQuestion) throw new Error("no question")
    return sessionApi.checkAnswer(numericSessionId, currentQuestion.question_id, answer)
  }

  const handleAnswer = (userAnswer: string, isCorrect: boolean) => {
    if (!currentQuestion) return
    const newAnswer: AnswerSubmission = {
      question_id: currentQuestion.question_id,
      word_id: currentQuestion.word_id,
      user_answer: userAnswer,
      is_correct: isCorrect,
    }
    setAnswers((prev) => [...prev, newAnswer])
  }

  const handleNext = async () => {
    if (isLast) {
      try {
        const result = await submitTest.mutateAsync({
          sessionId: numericSessionId,
          answers,
          knownWordIds: [],
        })
        navigate(`/session/${numericSessionId}/results`, { state: { result } })
      } catch {
        toast.error("Не удалось сохранить результаты теста")
      }
    } else {
      setCurrentIndex((prev) => prev + 1)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <div className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowExitDialog(true)}
            className="h-10 w-10"
            aria-label="Выйти из теста"
          >
            <X className="h-5 w-5" />
          </Button>
          <div className="flex-1 space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium">
                {currentIndex + 1} / {totalQuestions}
              </span>
              <span className="text-muted-foreground">Тест</span>
            </div>
            <Progress value={progress} className="h-2" />
          </div>
        </div>
      </div>

      <div className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">
        {currentQuestion && (
          <TestQuestionComponent
            key={currentQuestion.question_id}
            question={currentQuestion}
            checkAnswer={handleCheckAnswer}
            onSubmit={handleAnswer}
            onNext={handleNext}
            isLast={isLast}
          />
        )}
      </div>

      <Dialog open={showExitDialog} onOpenChange={setShowExitDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Выйти из теста?</DialogTitle>
            <DialogDescription>Прогресс теста будет потерян.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowExitDialog(false)}>
              Продолжить
            </Button>
            <Button onClick={() => navigate("/dashboard")}>Выйти</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}