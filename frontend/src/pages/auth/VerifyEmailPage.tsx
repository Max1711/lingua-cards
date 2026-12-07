import { useEffect, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { Loader2, MailCheck, AlertCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card"
import { authApi } from "@/features/auth/api"
import { useAuthStore } from "@/features/auth/store"
import { tokenStorage } from "@/shared/api/http"

type Status = "loading" | "success" | "error"

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get("token")
  const navigate = useNavigate()
  const setUser = useAuthStore((s) => s.setUser)
  const [status, setStatus] = useState<Status>(token ? "loading" : "error")

  useEffect(() => {
    if (!token) return
    let cancelled = false
    const verify = async () => {
      try {
        const tokens = await authApi.verifyEmail(token)
        tokenStorage.setTokens(tokens.access_token, tokens.refresh_token)
        const user = await authApi.me()
        if (cancelled) return
        setUser(user)
        setStatus("success")
        setTimeout(() => navigate("/onboarding"), 900)
      } catch {
        if (!cancelled) setStatus("error")
      }
    }
    verify()
    return () => {
      cancelled = true
    }
  }, [token, navigate, setUser])

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          {status === "loading" && <Loader2 className="h-10 w-10 animate-spin text-primary" />}
          {status === "success" && <MailCheck className="h-10 w-10 text-primary" />}
          {status === "error" && <AlertCircle className="h-10 w-10 text-destructive" />}
          <CardTitle className="text-2xl">
            {status === "loading" && "Подтверждаем e-mail…"}
            {status === "success" && "E-mail подтверждён!"}
            {status === "error" && "Не удалось подтвердить"}
          </CardTitle>
          <CardDescription>
            {status === "loading" && "Секунду, проверяем ссылку"}
            {status === "success" && "Перенаправляем на настройку профиля…"}
            {status === "error" && "Ссылка неверна или устарела. Попробуйте запросить новую."}
          </CardDescription>
        </CardHeader>
        {status === "error" && (
          <CardContent>
            <Button asChild variant="outline" className="w-full min-h-[44px]">
              <Link to="/login">Вернуться ко входу</Link>
            </Button>
          </CardContent>
        )}
      </Card>
    </div>
  )
}