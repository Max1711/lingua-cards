import { useState, useEffect } from "react"

// Кэш в памяти, чтобы не дёргать API повторно для одного слова
const audioCache = new Map<string, string | null>()

interface WordAudioResult {
  /** URL аудио для воспроизведения (null → использовать TTS) */
  audioUrl: string | null
  /** Идёт загрузка с внешнего API */
  isLoading: boolean
  /** Использовать синтез речи браузера как fallback */
  useTts: boolean
}

/**
 * Возвращает источник произношения слова с fallback-цепочкой:
 * 1. audio_dict_url из БД (приоритет, если админ добавил)
 * 2. Free Dictionary API (ТЗ п. 2.4 — открытые словарные API)
 * 3. Web Speech API (синтез браузера, последний резерв)
 */
export function useWordAudio(word: string, dictAudioUrl: string | null): WordAudioResult {
  const [audioUrl, setAudioUrl] = useState<string | null>(dictAudioUrl)
  const [isLoading, setIsLoading] = useState(false)
  const [useTts, setUseTts] = useState(false)

  useEffect(() => {
    // Приоритет 1: аудио из БД
    if (dictAudioUrl) {
      setAudioUrl(dictAudioUrl)
      setUseTts(false)
      setIsLoading(false)
      return
    }

    const key = word.toLowerCase().trim()

    // Проверяем кэш
    if (audioCache.has(key)) {
      const cached = audioCache.get(key)!
      setAudioUrl(cached)
      setUseTts(cached === null)
      setIsLoading(false)
      return
    }

    // Приоритет 2: Free Dictionary API
    let cancelled = false
    setIsLoading(true)

    fetch(`https://api.dictionaryapi.dev/api/v2/entries/en/${encodeURIComponent(key)}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })
      .then((data) => {
        if (cancelled) return

        // Ищем первую фонетику с непустым audio
        const phonetics: any[] = data?.[0]?.phonetics ?? []
        const withAudio = phonetics.find((p) => typeof p.audio === "string" && p.audio.length > 0)

        if (withAudio?.audio) {
          audioCache.set(key, withAudio.audio)
          setAudioUrl(withAudio.audio)
          setUseTts(false)
        } else {
          // Приоритет 3: Web Speech API
          audioCache.set(key, null)
          setAudioUrl(null)
          setUseTts(true)
        }
      })
      .catch(() => {
        if (cancelled) return
        // Ошибка сети — тоже fallback на TTS
        audioCache.set(key, null)
        setAudioUrl(null)
        setUseTts(true)
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [word, dictAudioUrl])

  return { audioUrl, isLoading, useTts }
}