import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { toast } from "sonner"
import { Sparkles } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { onboardingApi } from "@/features/onboarding/api"
import { useAuthStore } from "@/features/auth/store"
import { cn } from "@/lib/utils"

const LEVELS = [
  { code: "A1", label: "Начинающий" },
  { code: "A2", label: "Элементарный" },
  { code: "B1", label: "Средний" },
  { code: "B2", label: "Выше среднего" },
]

export function OnboardingPage() {
  const navigate = useNavigate()
  const { user, setUser } = useAuthStore()

  const [step, setStep] = useState<1 | 2>(1)
  const [showLevels, setShowLevels] = useState(false)
  const [level, setLevel] = useState<string>("A1")
  const [sessionSize, setSessionSize] = useState(5)
  const [pushEnabled, setPushEnabled] = useState(true)
  const [emailEnabled, setEmailEnabled] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Если уровень уже выбран ранее — онбординг не нужен
  useEffect(() => {
    if (user?.main_level_id != null) navigate("/dashboard", { replace: true })
  }, [user, navigate])

  const chooseLevel = (code: string) => {
    setLevel(code)
    setStep(2)
  }

  const finish = async () => {
    setIsSubmitting(true)
    try {
      const updated = await onboardingApi.saveSettings({
        main_level_code: level,
        session_size: sessionSize,
        push_notifications: pushEnabled,
        email_notifications: emailEnabled,
      })
      setUser(updated)
      toast.success("Добро пожаловать!", {
        description: "Начни первую сессию изучения слов",
      })
      navigate("/dashboard")
    } catch {
      toast.error("Не удалось сохранить настройки. Попробуйте ещё раз.")
    } finally {
      setIsSubmitting(false)
    }
  }

  // ---------- Шаг 1: выбор уровня ----------
  if (step === 1) {
    return (
      <div className="flex min-h-screen items-center justify-center px-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <Sparkles className="mb-2 h-10 w-10 text-primary" />
            <CardTitle className="text-2xl">Определим твой уровень</CardTitle>
            <CardDescription>С этого уровня мы будем подбирать слова для изучения</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Button
              variant="outline"
              className="w-full min-h-[44px] justify-start"
              onClick={() => chooseLevel("A1")}
            >
              Оставить по умолчанию (A1)
            </Button>

            <Button
              variant="outline"
              className="w-full min-h-[44px] justify-start"
              onClick={() => setShowLevels(!showLevels)}
            >
              Выбрать самому
            </Button>

            {showLevels && (
              <div className="grid grid-cols-2 gap-2 pt-1">
                {LEVELS.map((l) => (
                  <button
                    key={l.code}
                    type="button"
                    onClick={() => chooseLevel(l.code)}
                    className={cn(
                      "rounded-lg border px-4 py-3 text-left transition-colors",
                      "hover:border-primary hover:bg-accent",
                      level === l.code && "border-primary bg-accent"
                    )}
                  >
                    <span className="block font-semibold">{l.code}</span>
                    <span className="block text-xs text-muted-foreground">{l.label}</span>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    )
  }

  // ---------- Шаг 2: настройки ----------
  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-2xl">Почти готово</CardTitle>
          <CardDescription>Настрой обучение под себя — всё можно изменить позже</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* Размер сессии */}
          <div className="space-y-2">
            <Label>Новых слов в сессии</Label>
            <RadioGroup
              value={String(sessionSize)}
              onValueChange={(v) => setSessionSize(Number(v))}
              className="flex gap-4"
            >
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="5" id="size-5" />
                <Label htmlFor="size-5" className="font-normal">5 слов</Label>
              </div>
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="10" id="size-10" />
                <Label htmlFor="size-10" className="font-normal">10 слов</Label>
              </div>
            </RadioGroup>
          </div>

          {/* Каналы напоминаний */}
          <div className="space-y-2">
            <Label>Каналы напоминаний</Label>
            <div className="space-y-3">
              <div className="flex items-center space-x-3">
                <Checkbox
                  id="push"
                  checked={pushEnabled}
                  onCheckedChange={(v) => setPushEnabled(v === true)}
                />
                <Label htmlFor="push" className="font-normal">Push-уведомления</Label>
              </div>
              <div className="flex items-center space-x-3">
                <Checkbox
                  id="email"
                  checked={emailEnabled}
                  onCheckedChange={(v) => setEmailEnabled(v === true)}
                />
                <Label htmlFor="email" className="font-normal">E-mail напоминания</Label>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <Button variant="ghost" onClick={() => setStep(1)}>Назад</Button>
            <Button onClick={finish} disabled={isSubmitting} className="min-w-[120px]">
              {isSubmitting ? "Сохранение…" : "Готово"}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}