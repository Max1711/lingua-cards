import { useState, useEffect } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { ArrowLeft, ChevronLeft, ChevronRight, CheckCircle, X } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import { useSessionWords, useMarkWordKnown } from "@/features/session/model"
import { WordCard } from "./components/WordCard"

export function SessionLearnPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const numericSessionId = sessionId ? Number(sessionId) : null

  const wordsQuery = useSessionWords(numericSessionId)
  const markKnown = useMarkWordKnown()

  const [currentIndex, setCurrentIndex] = useState(0)
  // ID слов, помеченных как «знаю» — исключаем их из показа и теста (ТЗ п. 5.3)
  const [knownWordIds, setKnownWordIds] = useState<Set<number>>(new Set())
  const [showConfirmDialog, setShowConfirmDialog] = useState(false)
  const [showExitDialog, setShowExitDialog] = useState(false)

  // Активные карточки (без помеченных «знаю»)
  const activeWords = (wordsQuery.data ?? []).filter(
    (w) => !knownWordIds.has(w.id)
  )
  const currentWord = activeWords[currentIndex]
  const totalCards = activeWords.length

  // Сброс индекса, если после пометки «знаю» текущий индекс выходит за границы
  useEffect(() => {
    if (currentIndex >= totalCards && totalCards > 0) {
      setCurrentIndex(totalCards - 1)
    }
  }, [totalCards, currentIndex])

  if (!numericSessionId) {
    return <div className="p-4">Некорректный ID сессии</div>
  }

  // Состояния загрузки / ошибки
  if (wordsQuery.isLoading) {
    return (
      <div className="space-y-4 p-4">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-[600px] w-full" />
      </div>
    )
  }

  if (wordsQuery.isError || !wordsQuery.data) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p className="text-lg font-medium">Не удалось загрузить карточки</p>
        <Button onClick={() => navigate("/dashboard")} className="min-h-[44px]">
          На главную
        </Button>
      </div>
    )
  }

  // Граничный случай: все слова помечены «знаю» (ТЗ п. 5.6)
  if (totalCards === 0 && knownWordIds.size > 0) {
    return (
      <div className="flex min-h-[80vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <CheckCircle className="h-16 w-16 text-primary" />
        <h2 className="text-2xl font-bold">Все слова отмечены как известные!</h2>
        <p className="max-w-md text-muted-foreground">
          Отличная работа. Выберите новую сессию, чтобы выучить больше слов.
        </p>
        <Button
          size="lg"
          className="min-h-[48px]"
          onClick={() => navigate("/session/new")}
        >
          Начать новую сессию
        </Button>
      </div>
    )
  }

  if (totalCards === 0) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-4 text-center">
        <p>В сессии нет слов</p>
        <Button onClick={() => navigate("/dashboard")}>На главную</Button>
      </div>
    )
  }

  const progress = ((currentIndex + 1) / totalCards) * 100
  const isLast = currentIndex === totalCards - 1

  const handleNext = () => {
    if (!isLast) {
      setCurrentIndex(currentIndex + 1)
    } else {
      // Последняя карточка — переход к тесту (Сценарий 4, п. 7)
      navigate(`/session/${numericSessionId}/test`)
    }
  }

  const handlePrev = () => {
    if (currentIndex > 0) setCurrentIndex(currentIndex - 1)
  }

  const handleMarkKnown = () => {
    if (!currentWord) return
    setShowConfirmDialog(true)
  }

  const confirmMarkKnown = async () => {
    if (!currentWord) return
    const wordId = currentWord.id

    try {
      await markKnown.mutateAsync({
        sessionId: numericSessionId,
        wordId,
      })
      setKnownWordIds((prev) => new Set(prev).add(wordId))
      toast.success("Отмечено как известное", {
        description: "Слово вернётся через месяц для случайной проверки",
      })
      setShowConfirmDialog(false)
      // Переходим к следующей активной карточке (текущая уже исключена)
    } catch {
      toast.error("Не удалось отметить слово")
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      {/* Верхняя панель с прогрессом (sticky) */}
      <div className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowExitDialog(true)}
            className="h-10 w-10"
            aria-label="Выйти из сессии"
          >
            <X className="h-5 w-5" />
          </Button>
          <div className="flex-1 space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium">
                {currentIndex + 1} / {totalCards}
              </span>
              <span className="text-muted-foreground">
                {knownWordIds.size > 0 && `Знаю: ${knownWordIds.size}`}
              </span>
            </div>
            <Progress value={progress} className="h-2" />
          </div>
        </div>
      </div>

      {/* Карточка */}
      <div className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">
        {currentWord && <WordCard word={currentWord} />}
      </div>

      {/* Нижняя панель с действиями (sticky) */}
      <div className="sticky bottom-0 border-t bg-background/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-2 px-4 py-3 sm:gap-3">
          <Button
            variant="outline"
            size="lg"
            onClick={handlePrev}
            disabled={currentIndex === 0}
            className="min-h-[48px] min-w-[90px] sm:min-w-[110px]"
          >
            <ChevronLeft className="mr-1 h-4 w-4" />
            <span className="hidden sm:inline">Назад</span>
          </Button>

          <Button
            variant="secondary"
            size="lg"
            onClick={handleMarkKnown}
            disabled={markKnown.isPending}
            className="min-h-[48px] flex-1 sm:flex-none sm:min-w-[160px]"
          >
            <CheckCircle className="mr-2 h-4 w-4" />
            Я знаю это слово
          </Button>

          <Button
            size="lg"
            onClick={handleNext}
            className="min-h-[48px] min-w-[90px] sm:min-w-[110px]"
          >
            <span className="hidden sm:inline">{isLast ? "К тесту" : "Дальше"}</span>
            <span className="sm:hidden">{isLast ? "Тест" : "→"}</span>
            <ChevronRight className="ml-1 h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Модалка подтверждения «Я знаю» (Сценарий 4, п. 5) */}
      <Dialog open={showConfirmDialog} onOpenChange={setShowConfirmDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Уверены, что знаете это слово?</DialogTitle>
            <DialogDescription>
              Оно попадёт в выученные и вернётся в случайном повторении через месяц.
              Из текущей сессии и теста слово будет исключено.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowConfirmDialog(false)}>
              Отмена
            </Button>
            <Button onClick={confirmMarkKnown} disabled={markKnown.isPending}>
              {markKnown.isPending ? "Отмечаю…" : "Да, знаю"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Модалка выхода из сессии */}
      <Dialog open={showExitDialog} onOpenChange={setShowExitDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Выйти из сессии?</DialogTitle>
            <DialogDescription>
              Прогресс изучения сохранится, но тест не будет пройден.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowExitDialog(false)}>
              Продолжить
            </Button>
            <Button onClick={() => navigate("/dashboard")}>
              Выйти
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}