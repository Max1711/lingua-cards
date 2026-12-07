import { useEffect } from "react"
import { Toaster } from "sonner"
import { AppRouter } from "@/app/router"
import { useAuthStore } from "@/features/auth/store"

export function App() {
  const hydrate = useAuthStore((s) => s.hydrate)

  // КРИТИЧНО: восстанавливаем сессию при старте приложения.
  // Без этого вызова isLoading останется true навсегда.
  useEffect(() => {
    hydrate()
  }, [hydrate])

  return (
    <>
      <AppRouter />
      <Toaster richColors position="top-center" />
    </>
  )
}