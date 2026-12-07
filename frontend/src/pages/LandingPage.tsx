import { Link, Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { useAuthStore } from "@/features/auth/store"

export function LandingPage() {
  const { isAuthenticated, isLoading } = useAuthStore()

  if (isLoading) return null
  if (isAuthenticated) return <Navigate to="/dashboard" replace />

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 text-center">
      <h1 className="text-4xl font-bold tracking-tight">LinguaCards</h1>
      <p className="mt-3 max-w-md text-muted-foreground">
        Изучайте английские слова по методу интервального повторения — с картинками,
        примерами и умными напоминаниями.
      </p>

      <div className="mt-8 flex flex-col gap-3 sm:flex-row">
        <Button asChild size="lg" className="min-h-[44px] min-w-[160px]">
          <Link to="/register">Регистрация</Link>
        </Button>
        <Button asChild variant="outline" size="lg" className="min-h-[44px] min-w-[160px]">
          <Link to="/login">Войти</Link>
        </Button>
      </div>

      <div className="mt-10 flex gap-5 text-sm text-muted-foreground">
        <Link to="/privacy" className="hover:underline">Политика приватности</Link>
        <Link to="/terms" className="hover:underline">Условия использования</Link>
      </div>
    </div>
  )
}