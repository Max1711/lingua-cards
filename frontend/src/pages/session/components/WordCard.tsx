import { useState, useRef, useEffect } from "react"
import { Volume2, Pause, ImageOff, Loader2 } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { WordCard as WordCardType } from "@/features/session/api"
import { useWordAudio } from "@/shared/hooks/useWordAudio"

interface WordCardProps {
  word: WordCardType
}

export function WordCard({ word }: WordCardProps) {
  const [isPlaying, setIsPlaying] = useState(false)
  const [imageLoaded, setImageLoaded] = useState(false)
  const [imageError, setImageError] = useState(false)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null)

  const { audioUrl, isLoading, useTts } = useWordAudio(word.word, word.audio_dict_url)

  // Сбрасываем состояние при смене слова
  useEffect(() => {
    setIsPlaying(false)
    setImageLoaded(false)
    setImageError(false)
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
      audioRef.current = null
    }
    if (utteranceRef.current) {
      window.speechSynthesis.cancel()
      utteranceRef.current = null
    }
  }, [word.id])

  const playWithTts = () => {
    if (!("speechSynthesis" in window)) return

    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(word.word)
    utterance.lang = "en-US"
    utterance.rate = 0.9
    utterance.onstart = () => setIsPlaying(true)
    utterance.onend = () => setIsPlaying(false)
    utterance.onerror = () => setIsPlaying(false)
    utteranceRef.current = utterance
    window.speechSynthesis.speak(utterance)
  }

  const playWithFile = (url: string) => {
    if (!audioRef.current) {
      audioRef.current = new Audio(url)
      audioRef.current.onended = () => setIsPlaying(false)
      audioRef.current.onerror = () => setIsPlaying(false)
    }

    if (isPlaying) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
      setIsPlaying(false)
    } else {
      audioRef.current.play()
        .then(() => setIsPlaying(true))
        .catch(() => setIsPlaying(false))
    }
  }

  const handlePlayAudio = () => {
    if (isLoading) return

    if (useTts) {
      playWithTts()
    } else if (audioUrl) {
      playWithFile(audioUrl)
    }
  }

  return (
    <Card className="overflow-hidden">
      {/* Картинка со скелетоном */}
      <div className="relative aspect-video w-full bg-muted">
        {word.image_url && !imageError ? (
          <>
            {!imageLoaded && <Skeleton className="absolute inset-0 h-full w-full" />}
            <img
              src={word.image_url}
              alt={word.word}
              className={`h-full w-full object-cover transition-opacity ${
                imageLoaded ? "opacity-100" : "opacity-0"
              }`}
              loading="lazy"
              onLoad={() => setImageLoaded(true)}
              onError={() => setImageError(true)}
            />
          </>
        ) : (
          <div className="flex h-full w-full items-center justify-center text-muted-foreground">
            <ImageOff className="h-12 w-12" />
          </div>
        )}
      </div>

      <CardContent className="space-y-4 pt-6">
        {/* Слово + бейджи */}
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <h2 className="break-words text-3xl font-bold">{word.word}</h2>
            {word.transcription && (
              <p className="mt-1 font-mono text-lg text-muted-foreground">
                {word.transcription}
              </p>
            )}
          </div>
          <div className="flex flex-shrink-0 flex-col gap-1">
            <Badge variant="outline" className="justify-center">
              {word.level_code}
            </Badge>
            <Badge variant="secondary" className="justify-center text-xs">
              {word.part_of_speech}
            </Badge>
          </div>
        </div>

        {/* Описание */}
        {word.description && (
          <p className="text-base leading-relaxed text-foreground/90">
            {word.description}
          </p>
        )}

        {/* Кнопка произношения — теперь всегда видна */}
        <Button
          variant="outline"
          size="lg"
          onClick={handlePlayAudio}
          disabled={isLoading}
          className="w-full min-h-[48px]"
        >
          {isLoading ? (
            <>
              <Loader2 className="mr-2 h-5 w-5 animate-spin" />
              Загрузка…
            </>
          ) : isPlaying ? (
            <>
              <Pause className="mr-2 h-5 w-5" />
              Остановить
            </>
          ) : (
            <>
              <Volume2 className="mr-2 h-5 w-5" />
              Прослушать произношение
            </>
          )}
        </Button>
        {useTts && !isLoading && (
          <p className="-mt-2 text-center text-xs text-muted-foreground">
            Произношение синтезируется браузером
          </p>
        )}

        {/* Примеры использования */}
        {word.examples.length > 0 && (
          <div className="space-y-3 border-t pt-4">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
              Примеры
            </h3>
            {word.examples.map((example) => (
              <div key={example.id} className="space-y-1 rounded-md bg-muted/50 p-3">
                <p className="text-base leading-relaxed">
                  {highlightWord(example.sentence, word.word)}
                </p>
              </div>
            ))}
          </div>
        )}

        {/* Категория */}
        {word.category_name && (
          <p className="text-xs text-muted-foreground">
            Категория:{" "}
            <span className="font-medium text-foreground">{word.category_name}</span>
          </p>
        )}
      </CardContent>
    </Card>
  )
}

/**
 * Выделяет изучаемое слово в примере жирным цветом (ТЗ п. 5.a).
 */
function highlightWord(sentence: string, word: string): React.ReactNode {
  const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
  const regex = new RegExp(`\\b(${escaped})\\b`, "gi")
  const parts = sentence.split(regex)

  return (
    <>
      {parts.map((part, i) =>
        regex.test(part) ? (
          <span key={i} className="font-semibold text-primary">
            {part}
          </span>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  )
}