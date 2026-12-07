import { useNavigate } from "react-router-dom"
import { BookOpen, RotateCcw, AlertCircle, Flame, TrendingUp } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { useAuthStore } from "@/features/auth/store"
import { useReviewQueue, useCreateReviewSession } from "@/features/session/model"
import { useStats } from "@/features/stats/model"

export function DashboardPage() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const reviewQuery = useReviewQueue()
  const statsQuery = useStats()
  const createReviewSession = useCreateReviewSession()

  const handleStartReview = async () => {
    try {
      const session = await createReviewSession.mutateAsync()
      navigate(`/session/${session.id}/review`)  // ← ИЗМЕНЕНО: было /learn
    } catch (err) {
      toast.error("Не удалось начать повторение")
    }
  }

  const handleStartNewWords = () => {
    navigate("/session/new")
  }

  // Состояние загрузки
  if (reviewQuery.isLoading || statsQuery.isLoading) {
    return (
      <div className="space-y-4 p-4">
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }

  const reviewQueue = reviewQuery.data
  const stats = statsQuery.data

  return (
    <div className="space-y-4 p-4">
      {/* Заголовок */}
      <div>
        <h1 className="text-2xl font-bold">Привет, {user?.email?.split("@")[0]}!</h1>
        <p className="text-sm text-muted-foreground">Продолжай учиться</p>
      </div>

      {/* Блок повторений (приоритетный) */}
      {reviewQueue && reviewQueue.total_due > 0 ? (
        <Card className="border-primary bg-primary/5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <RotateCcw className="h-5 w-5" />
              Повторение
            </CardTitle>
            <CardDescription>
              {reviewQueue.total_due} {reviewQueue.total_due === 1 ? "слово" : "слов"} к повторению
              {reviewQueue.overdue_count > 0 && (
                <Badge variant="destructive" className="ml-2">
                  просрочено: {reviewQueue.overdue_count}
                </Badge>
              )}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              size="lg"
              className="w-full min-h-[48px]"
              onClick={handleStartReview}
              disabled={createReviewSession.isPending}
            >
              {createReviewSession.isPending ? "Запуск…" : "Начать повторение"}
            </Button>
          </CardContent>
        </Card>
      ) : (
        <Card className="border-dashed">
          <CardContent className="flex items-center gap-3 py-6">
            <div className="rounded-full bg-green-100 p-3">
              <AlertCircle className="h-6 w-6 text-green-600" />
            </div>
            <div className="flex-1">
              <p className="font-medium">Всё по плану!</p>
              <p className="text-sm text-muted-foreground">
                Возвращайся позже или выучи новые слова
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Блок "Учить новые слова" */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BookOpen className="h-5 w-5" />
            Учить новые слова
          </CardTitle>
          <CardDescription>Расширяй свой словарный запас</CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            size="lg"
            className="w-full min-h-[48px]"
            onClick={handleStartNewWords}
          >
            Выбрать сессию
          </Button>
        </CardContent>
      </Card>

      {/* Стрик */}
      {stats && (
        <Card>
          <CardContent className="flex items-center gap-3 py-6">
            <Flame className="h-8 w-8 text-orange-500" />
            <div>
              <p className="text-2xl font-bold">{stats.streak_days} дней</p>
              <p className="text-sm text-muted-foreground">подряд</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Прогресс уровня */}
      {stats && stats.level_progress && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <TrendingUp className="h-5 w-5" />
              Прогресс уровня {stats.level_progress.level_code}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <div className="mb-1 flex justify-between text-sm">
                <span>Начато</span>
                <span>{stats.level_progress.started_percent}%</span>
              </div>
              <Progress value={stats.level_progress.started_percent} className="h-2" />
            </div>
            <div>
              <div className="mb-1 flex justify-between text-sm">
                <span>Выучено</span>
                <span>{stats.level_progress.learned_percent}%</span>
              </div>
              <Progress value={stats.level_progress.learned_percent} className="h-2" />
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}