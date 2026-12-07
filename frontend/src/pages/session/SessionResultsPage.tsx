import { useNavigate, useParams, useLocation } from "react-router-dom"
import { CheckCircle, XCircle, AlertTriangle, Loader2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { SubmitTestResponse } from "@/features/session/api"
import { useCreateRelearnSession } from "@/features/session/model"

export function SessionResultsPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const location = useLocation()
  const createRelearn = useCreateRelearnSession()

  const result = location.state?.result as SubmitTestResponse | undefined

  if (!result) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p>Результаты не найдены</p>
        <Button onClick={() => navigate("/dashboard")}>На главную</Button>
      </div>
    )
  }

  const {
    total_words,
    successful_words,
    failed_words,
    word_results,
    next_review_in_minutes,
  } = result
  const failedWords = word_results.filter((w) => !w.success)
  const hasErrors = failedWords.length > 0

  const handleFinish = () => {
    toast.success(`Отличная работа! Через ~${next_review_in_minutes} минут напомню о повторении`)
    navigate("/dashboard")
  }

  const handleRelearn = async () => {
    // Отладочные логи — увидим точную причину в консоли браузера
    console.log("=== RELEARN DEBUG ===")
    console.log("sessionId from URL:", sessionId)
    console.log("result object:", result)
    console.log("word_results:", result?.word_results)
  
    const failedWords = result?.word_results?.filter((w) => !w.success) ?? []
    console.log("failedWords:", failedWords)
  
    const failedWordIds = failedWords.map((w) => w.word_id)
    console.log("failedWordIds:", failedWordIds)
    console.log("createRelearn hook:", createRelearn)
    console.log("====================")

    if (!sessionId) {
      toast.error("Нет ID сессии")
      return
    }
    if (failedWordIds.length === 0) {
      toast.error("Нет проваленных слов для повторения")
      return
    }

    try {
      const newSession = await createRelearn.mutateAsync({
        sessionId: Number(sessionId),
        wordIds: failedWordIds,
      })
      console.log("Relearn session created:", newSession)
      toast.info("Повторяем проваленные слова")
      navigate(`/session/${newSession.id}/learn`)
    } catch (err) {
      console.error("Relearn error:", err)
      toast.error("Не удалось запустить ре-обучение: " + (err instanceof Error ? err.message : "неизвестная ошибка"))
    }
  }

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 px-4 py-8">
      {/* Заголовок */}
      <div className="text-center">
        <h1 className="text-3xl font-bold">Итоги сессии</h1>
        <p className="mt-2 text-muted-foreground">
          Выучено: {successful_words} из {total_words}
        </p>
      </div>

      {/* Статистика */}
      <Card>
        <CardContent className="pt-6">
          <div className="grid grid-cols-2 gap-4">
            <div className="text-center">
              <CheckCircle className="mx-auto h-12 w-12 text-green-600" />
              <p className="mt-2 text-2xl font-bold">{successful_words}</p>
              <p className="text-sm text-muted-foreground">Успешно</p>
            </div>
            <div className="text-center">
              <XCircle className="mx-auto h-12 w-12 text-red-600" />
              <p className="mt-2 text-2xl font-bold">{failed_words}</p>
              <p className="text-sm text-muted-foreground">Ошибки</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Напоминание о повторении */}
      <Card className="border-blue-500 bg-blue-50 dark:bg-blue-950">
        <CardContent className="flex items-start gap-3 pt-6">
          <AlertTriangle className="h-5 w-5 flex-shrink-0 text-blue-600" />
          <div>
            <p className="font-medium text-blue-900 dark:text-blue-100">
              Следующее повторение через ~{next_review_in_minutes} минут
            </p>
            <p className="mt-1 text-sm text-blue-700 dark:text-blue-300">
              Мы отправим уведомление, когда придёт время повторить слова.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Список ошибок */}
      {hasErrors && (
        <Card>
          <CardContent className="pt-6">
            <h2 className="mb-4 text-lg font-semibold">Слова с ошибками</h2>
            <div className="space-y-3">
              {failedWords.map((w) => (
                <div
                  key={w.word_id}
                  className="flex items-center justify-between rounded-lg border p-3"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{w.word}</span>
                    {w.is_difficult && <Badge variant="destructive">сложное</Badge>}
                  </div>
                  <XCircle className="h-5 w-5 text-red-600" />
                </div>
              ))}
            </div>

            {/* Кнопка ре-обучения (Сценарий 6, шаг 3) */}
            <Button
              variant="outline"
              className="mt-4 min-h-[44px] w-full"
              onClick={handleRelearn}
              disabled={createRelearn.isPending}
            >
              {createRelearn.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Запуск…
                </>
              ) : (
                "Повторить ошибки сейчас"
              )}
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Кнопка завершения (Сценарий 6, шаг 4) */}
      <Button size="lg" className="min-h-[48px] w-full" onClick={handleFinish}>
        Завершить
      </Button>
    </div>
  )
}