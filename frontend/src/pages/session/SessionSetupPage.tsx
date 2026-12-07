import { useState, useMemo } from "react"
import { useNavigate } from "react-router-dom"
import { ArrowLeft, AlertCircle, Info } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { useSessionOptions, useCreateSession } from "@/features/session/model"
import { cn } from "@/lib/utils"

export function SessionSetupPage() {
  const navigate = useNavigate()
  const optionsQuery = useSessionOptions()
  const createSession = useCreateSession()

  const [selectedLevelId, setSelectedLevelId] = useState<number | null>(null)
  const [selectedCategoryIds, setSelectedCategoryIds] = useState<number[] | null>(null)
  const [selectedSize, setSelectedSize] = useState<number>(5)

  // Инициализация значений по умолчанию после загрузки опций
  useMemo(() => {
    if (optionsQuery.data && selectedLevelId === null) {
      setSelectedLevelId(optionsQuery.data.default_level_id ?? optionsQuery.data.levels[0]?.id ?? null)
      setSelectedSize(optionsQuery.data.default_session_size)
    }
  }, [optionsQuery.data, selectedLevelId])

  if (optionsQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }

  if (optionsQuery.isError || !optionsQuery.data) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
        <AlertCircle className="h-12 w-12 text-muted-foreground" />
        <p className="text-lg font-medium">Не удалось загрузить опции</p>
        <Button onClick={() => optionsQuery.refetch()} className="min-h-[44px]">
          Повторить
        </Button>
      </div>
    )
  }

  const options = optionsQuery.data
  const selectedLevel = options.levels.find((l) => l.id === selectedLevelId)
  const remainingOnLevel = selectedLevel?.remaining_new_words ?? 0

  // Подсказка о расширении (Сценарий 3, шаг 3)
  const needsExpansion = remainingOnLevel < selectedSize && remainingOnLevel > 0
  const noWordsAvailable = remainingOnLevel === 0 && !options.levels.some((l) => l.remaining_new_words > 0)

  const handleToggleCategory = (catIds: number[]) => {
    if (selectedCategoryIds === null) {
      // Был "Все категории" — переключаемся на конкретную группу
      setSelectedCategoryIds(catIds)
    } else if (
      selectedCategoryIds.length === catIds.length &&
      catIds.every((id) => selectedCategoryIds.includes(id))
    ) {
      // Эта группа уже выбрана — снимаем выбор (возвращаемся к "Все категории")
      setSelectedCategoryIds(null)
    } else {
      // Выбираем новую группу
      setSelectedCategoryIds(catIds)
    }
  }

  const handleStart = async () => {
    if (!selectedLevelId) return

    try {
      const session = await createSession.mutateAsync({
        level_id: selectedLevelId,
        category_ids: selectedCategoryIds,
        size: selectedSize,
      })
      // Переход к карточкам (Сценарий 4)
      navigate(`/session/${session.id}/learn`)
    } catch (err) {
      // Ошибка уже обработана в mutation
    }
  }

  return (
    <div className="space-y-4">
      {/* Заголовок с кнопкой «Назад» */}
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" onClick={() => navigate(-1)} className="h-10 w-10">
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <h1 className="text-2xl font-bold">Учить новые слова</h1>
      </div>

      {/* Выбор уровня */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Уровень</CardTitle>
          <CardDescription>Выберите уровень сложности слов</CardDescription>
        </CardHeader>
        <CardContent>
          <RadioGroup
            value={String(selectedLevelId ?? "")}
            onValueChange={(v) => setSelectedLevelId(Number(v))}
            className="grid grid-cols-1 gap-3 sm:grid-cols-2"
          >
            {options.levels.map((level) => (
              <div
                key={level.id}
                className={cn(
                  "relative flex flex-col rounded-lg border p-3 transition-colors cursor-pointer",
                  "hover:border-primary hover:bg-accent",
                  selectedLevelId === level.id && "border-primary bg-accent"
                )}
                onClick={() => setSelectedLevelId(level.id)}
              >
                <Label className="flex cursor-pointer items-start gap-2">
                  <RadioGroupItem value={String(level.id)} className="mt-1" />
                  <div className="flex-1">
                    <span className="font-semibold">{level.code}</span>
                    <span className="ml-2 text-sm text-muted-foreground">{level.name}</span>
                    <p className="mt-1 text-xs text-muted-foreground">
                      осталось {level.remaining_new_words} слов
                    </p>
                  </div>
                </Label>
              </div>
            ))}
          </RadioGroup>
        </CardContent>
      </Card>

      {/* Выбор категории (опционально) */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Категория</CardTitle>
          <CardDescription>Фильтр по темам (опционально)</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            <Button
              variant={selectedCategoryIds === null ? "default" : "outline"}
              size="sm"
              onClick={() => setSelectedCategoryIds(null)}
              className="min-h-[36px]"
            >
              Все категории
            </Button>
            {options.categories.slice(0, 15).map((cat) => {
              const isSelected =
                selectedCategoryIds !== null &&
                selectedCategoryIds.length === cat.category_ids.length &&
                cat.category_ids.every((id) => selectedCategoryIds!.includes(id))

              return (
                <Button
                  key={cat.key}
                  variant={isSelected ? "default" : "outline"}
                  size="sm"
                  onClick={() => handleToggleCategory(cat.category_ids)}
                  className="min-h-[36px]"
                >
                  {cat.name} ({cat.words_count})
                </Button>
              )
            })}
          </div>
          {options.categories.length > 15 && (
            <p className="mt-2 text-xs text-muted-foreground">
              Показаны первые 15 категорий из {options.categories.length}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Размер сессии */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Размер сессии</CardTitle>
          <CardDescription>Сколько слов выучить за раз</CardDescription>
        </CardHeader>
        <CardContent>
          <RadioGroup
            value={String(selectedSize)}
            onValueChange={(v) => setSelectedSize(Number(v))}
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
        </CardContent>
      </Card>

      {/* Подсказка о расширении (Сценарий 3, шаг 3) */}
      {needsExpansion && (
        <Card className="border-blue-500 bg-blue-50 dark:bg-blue-950">
          <CardContent className="flex items-start gap-3 pt-6">
            <Info className="h-5 w-5 text-blue-600 flex-shrink-0" />
            <div>
              <p className="font-medium text-blue-900 dark:text-blue-100">
                Недостаточно слов на этом уровне
              </p>
              <p className="mt-1 text-sm text-blue-700 dark:text-blue-300">
                На уровне {selectedLevel?.code} осталось {remainingOnLevel} слов.
                Сессия будет дополнена {selectedSize - remainingOnLevel} словами со следующего уровня.
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Граничный случай: нет слов нигде (Сценарий 3, шаг 5) */}
      {noWordsAvailable && (
        <Card className="border-dashed">
          <CardContent className="py-8 text-center">
            <p className="font-medium">Новых слов пока нет 📚</p>
            <p className="mt-1 text-sm text-muted-foreground">
              База пополняется. Перейдите к повторениям или попробуйте позже.
            </p>
            <Button
              variant="outline"
              className="mt-4 min-h-[44px]"
              onClick={() => navigate("/review")}
            >
              Перейти к повторениям
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Кнопка «Начать» */}
      {!noWordsAvailable && (
        <Button
          size="lg"
          className="w-full min-h-[48px]"
          onClick={handleStart}
          disabled={createSession.isPending || !selectedLevelId}
        >
          {createSession.isPending ? "Создание…" : "Начать сессию"}
        </Button>
      )}
    </div>
  )
}