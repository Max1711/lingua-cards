import { useState } from "react"
import { CheckCircle, XCircle, Loader2, Play } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent } from "@/components/ui/card"
import { TestQuestion as TestQuestionType } from "@/features/session/api"
import { cn } from "@/lib/utils"

interface TestQuestionProps {
  question: TestQuestionType
  /** Серверная проверка ответа (ТЗ п.2, п.7). Обязательна: правильный ответ не отдаётся клиенту. */
  checkAnswer?: (answer: string) => Promise<{ is_correct: boolean; correct_answer: string }>
  onSubmit: (answer: string, isCorrect: boolean) => void
  onNext: () => void
  isLast: boolean
}

export function TestQuestion({ question, checkAnswer, onSubmit, onNext, isLast }: TestQuestionProps) {
  const [userAnswer, setUserAnswer] = useState("")
  const [selectedOption, setSelectedOption] = useState<string | null>(null)
  const [showResult, setShowResult] = useState(false)
  const [isCorrect, setIsCorrect] = useState(false)
  const [serverCorrectAnswer, setServerCorrectAnswer] = useState<string | undefined>(undefined)
  const [checking, setChecking] = useState(false)

  const revealedAnswer = serverCorrectAnswer ?? question.correct_answer ?? undefined

  const finishCheck = (answer: string, correct: boolean, revealed: string | undefined) => {
    setIsCorrect(correct)
    if (revealed) setServerCorrectAnswer(revealed)
    setShowResult(true)
    onSubmit(answer, correct)
  }

  const handleSubmit = async () => {
    const answer = question.input_mode ? userAnswer : selectedOption || ""
    // Fallback для старых данных с correct_answer (локальная проверка)
    if (!checkAnswer && question.correct_answer) {
      const correct = question.input_mode
        ? checkAnswerWithTolerance(answer, question.correct_answer)
        : answer === question.correct_answer
      finishCheck(answer, correct, question.correct_answer)
      return
    }
    if (!checkAnswer) return
    setChecking(true)
    try {
      const res = await checkAnswer(answer)
      finishCheck(answer, res.is_correct, res.correct_answer)
    } catch {
      // Сеть недоступна — засчитываем по серверной проверке при submit-test
      finishCheck(answer, false, undefined)
    } finally {
      setChecking(false)
    }
  }

  const handleNext = () => {
    // Сброс локального состояния
    setUserAnswer("")
    setSelectedOption(null)
    setShowResult(false)
    setIsCorrect(false)
    setServerCorrectAnswer(undefined)
    // Переключение на следующий вопрос в родителе
    onNext()
  }

  const renderStimulus = () => {
    if (question.test_type === "T4") {
      // Для T4 слово скрыто; аудио произносит целевое слово, которое
      // фронтенд получает из options (один из вариантов — правильный).
      // AudioStimulus использует speechSynthesis по слову из стимула, если доступно.
      return <AudioStimulus word={revealedAnswer ?? ""} prompt={question.prompt} />
    }
    return <p className="text-xl leading-relaxed">{question.prompt}</p>
  }

  return (
    <Card className="overflow-hidden">
      <CardContent className="space-y-6 pt-6">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            {getTestTypeName(question.test_type)}
          </span>
        </div>

        {renderStimulus()}

        {question.input_mode ? (
          <InputField
            value={userAnswer}
            onChange={setUserAnswer}
            disabled={showResult}
            correctAnswer={showResult ? revealedAnswer : undefined}
            isCorrect={showResult ? isCorrect : undefined}
          />
        ) : (
          <OptionsList
            options={question.options || []}
            selectedOption={selectedOption}
            correctAnswer={showResult ? revealedAnswer : undefined}
            onSelect={setSelectedOption}
            showResult={showResult}
          />
        )}

        {showResult && (
          <div
            className={cn(
              "rounded-lg p-4",
              isCorrect ? "bg-green-50 dark:bg-green-950" : "bg-red-50 dark:bg-red-950"
            )}
          >
            <div className="flex items-start gap-3">
              {isCorrect ? (
                <CheckCircle className="h-6 w-6 flex-shrink-0 text-green-600" />
              ) : (
                <XCircle className="h-6 w-6 flex-shrink-0 text-red-600" />
              )}
              <div className="flex-1">
                <p className="font-semibold">{isCorrect ? "Верно! ✅" : "Неверно ❌"}</p>
                {!isCorrect && (
                  <p className="mt-1 text-sm">
                    Правильный ответ:{" "}
                    <span className="font-medium">{revealedAnswer ?? "—"}</span>
                  </p>
                )}
                {question.test_type === "T10" && question.example_sentence && !isCorrect && (
                  <p className="mt-2 text-sm text-muted-foreground">
                    Пример: {question.example_sentence}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {!showResult ? (
          <Button
            size="lg"
            className="min-h-[48px] w-full"
            onClick={handleSubmit}
            disabled={checking || (question.input_mode ? !userAnswer.trim() : !selectedOption)}
          >
            {checking ? "Проверка…" : "Проверить"}
          </Button>
        ) : (
          <Button size="lg" className="min-h-[48px] w-full" onClick={handleNext}>
            {isLast ? "Завершить тест" : "Дальше"}
          </Button>
        )}
      </CardContent>
    </Card>
  )
}

function OptionsList({
  options,
  selectedOption,
  correctAnswer,
  onSelect,
  showResult,
}: {
  options: string[]
  selectedOption: string | null
  correctAnswer?: string
  onSelect: (option: string) => void
  showResult: boolean
}) {
  return (
    <div className="space-y-2">
      {options.map((option, i) => {
        const isSelected = selectedOption === option
        const isCorrectOption = option === correctAnswer
        const showCorrect = showResult && isCorrectOption
        const showWrong = showResult && isSelected && !isCorrectOption

        return (
          <button
            key={i}
            onClick={() => !showResult && onSelect(option)}
            disabled={showResult}
            className={cn(
              "w-full rounded-lg border p-4 text-left transition-colors",
              "hover:border-primary hover:bg-accent disabled:cursor-not-allowed",
              isSelected && !showResult && "border-primary bg-accent",
              showCorrect && "border-green-600 bg-green-50 dark:bg-green-950",
              showWrong && "border-red-600 bg-red-50 dark:bg-red-950"
            )}
          >
            <span className="text-base">{option}</span>
          </button>
        )
      })}
    </div>
  )
}

function InputField({
  value,
  onChange,
  disabled,
  correctAnswer,
  isCorrect,
}: {
  value: string
  onChange: (v: string) => void
  disabled: boolean
  correctAnswer?: string
  isCorrect?: boolean
}) {
  return (
    <div className="space-y-2">
      <Input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Введите слово"
        disabled={disabled}
        className={cn(
          "min-h-[48px] text-lg",
          disabled && isCorrect === true && "border-green-600 bg-green-50",
          disabled && isCorrect === false && "border-red-600 bg-red-50"
        )}
      />
      {disabled && isCorrect === false && correctAnswer && (
        <p className="text-sm text-red-600">
          Правильно: <span className="font-semibold">{correctAnswer}</span>
        </p>
      )}
    </div>
  )
}

function AudioStimulus({ word, prompt }: { word: string; prompt: string }) {
  const [isPlaying, setIsPlaying] = useState(false)
  const [isLoading, setIsLoading] = useState(false)

  const playAudio = async () => {
    setIsLoading(true)
    try {
      const res = await fetch(
        `https://api.dictionaryapi.dev/api/v2/entries/en/${encodeURIComponent(word)}`
      )
      const data = await res.json()
      const phonetics = data?.[0]?.phonetics ?? []
      const withAudio = phonetics.find((p: any) => p.audio)

      if (withAudio?.audio) {
        const audio = new Audio(withAudio.audio)
        audio.onended = () => setIsPlaying(false)
        await audio.play()
        setIsPlaying(true)
      } else if ("speechSynthesis" in window) {
        const utterance = new SpeechSynthesisUtterance(word)
        utterance.lang = "en-US"
        utterance.onstart = () => setIsPlaying(true)
        utterance.onend = () => setIsPlaying(false)
        window.speechSynthesis.speak(utterance)
      }
    } catch (err) {
      console.error("Audio error:", err)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="space-y-3">
      <p className="text-xl leading-relaxed">{prompt}</p>
      <Button
        variant="outline"
        size="lg"
        onClick={playAudio}
        disabled={isLoading}
        className="min-h-[48px] w-full"
      >
        {isLoading ? (
          <>
            <Loader2 className="mr-2 h-5 w-5 animate-spin" />
            Загрузка…
          </>
        ) : isPlaying ? (
          <>
            <Play className="mr-2 h-5 w-5" />
            Проигрывается…
          </>
        ) : (
          <>
            <Play className="mr-2 h-5 w-5" />
            Прослушать ещё раз
          </>
        )}
      </Button>
    </div>
  )
}

function getTestTypeName(type: string): string {
  const names: Record<string, string> = {
    T1: "Значение",
    T2: "Слово по значению",
    T4: "На слух",
    T6: "Ввод",
    T10: "Пропуск в примере",
  }
  return names[type] || type
}

function checkAnswerWithTolerance(userAnswer: string, correctAnswer: string): boolean {
  const user = userAnswer.trim().toLowerCase()
  const correct = correctAnswer.trim().toLowerCase()
  if (user === correct) return true
  return levenshteinDistance(user, correct) <= 1
}

function levenshteinDistance(a: string, b: string): number {
  const matrix: number[][] = []
  for (let i = 0; i <= b.length; i++) matrix[i] = [i]
  for (let j = 0; j <= a.length; j++) matrix[0][j] = j
  for (let i = 1; i <= b.length; i++) {
    for (let j = 1; j <= a.length; j++) {
      if (b[i - 1] === a[j - 1]) {
        matrix[i][j] = matrix[i - 1][j - 1]
      } else {
        matrix[i][j] = Math.min(
          matrix[i - 1][j - 1] + 1,
          matrix[i][j - 1] + 1,
          matrix[i - 1][j] + 1
        )
      }
    }
  }
  return matrix[b.length][a.length]
}