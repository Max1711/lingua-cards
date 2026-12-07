import { useNavigate, useParams, useLocation } from "react-router-dom"
import { CheckCircle, XCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

export function ReviewResultsPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const location = useLocation()

  const { stats, totalQuestions } = location.state as {
    stats: { correct: number; wrong: number }
    totalQuestions: number
  }

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 px-4 py-8">
      <div className="text-center">
        <h1 className="text-3xl font-bold">Итоги повторения</h1>
        <p className="mt-2 text-muted-foreground">
          Повторено: {totalQuestions} слов
        </p>
      </div>

      <Card>
        <CardContent className="pt-6">
          <div className="grid grid-cols-2 gap-4">
            <div className="text-center">
              <CheckCircle className="mx-auto h-12 w-12 text-green-600" />
              <p className="mt-2 text-2xl font-bold">{stats.correct}</p>
              <p className="text-sm text-muted-foreground">Верно</p>
            </div>
            <div className="text-center">
              <XCircle className="mx-auto h-12 w-12 text-red-600" />
              <p className="mt-2 text-2xl font-bold">{stats.wrong}</p>
              <p className="text-sm text-muted-foreground">Ошибки</p>
            </div>
          </div>
        </CardContent>
      </Card>

      <Button
        size="lg"
        className="w-full min-h-[48px]"
        onClick={() => navigate("/dashboard")}
      >
        Готово
      </Button>
    </div>
  )
}