import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { z } from "zod"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card"
import {
  Form, FormControl, FormField, FormItem, FormLabel, FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { useAuthStore } from "@/features/auth/store"

const loginSchema = z.object({
  email: z.string().email("Неверный формат e-mail"),
  password: z.string().min(1, "Введите пароль"),
})

type LoginForm = z.infer<typeof loginSchema>

export function LoginPage() {
  const navigate = useNavigate()
  const login = useAuthStore((s) => s.login)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const form = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  })

  const onSubmit = async (values: LoginForm) => {
    setIsSubmitting(true)
    try {
      const user = await login(values.email, values.password)
      // Если уровень ещё не выбран — ведём в онбординг, иначе на дашборд
      navigate(user.main_level_id == null ? "/onboarding" : "/dashboard")
    } catch (e: unknown) {
      const err = e as { response?: { status?: number; data?: unknown } }
      const data = err?.response?.data as
        | { detail?: string | { code?: string } }
        | undefined
      const detail = data?.detail
      const code = typeof detail === "object" ? detail?.code : undefined
      if (err?.response?.status === 403 && code === "email_not_verified") {
        toast.error(
          "E-mail не подтверждён. Проверьте письмо со ссылкой подтверждения.",
          { duration: 8000 },
        )
      } else if (err?.response?.status === 403) {
        toast.error(typeof detail === "string" ? detail : "Аккаунт заблокирован")
      } else if (err?.response?.status === 429) {
        toast.error("Слишком много попыток входа. Повторите позже.")
      } else {
        toast.error("Неверный e-mail или пароль")
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-2xl">Вход</CardTitle>
          <CardDescription>Введите e-mail и пароль, чтобы продолжить</CardDescription>
        </CardHeader>
        <CardContent>
          <Form {...form}>
            <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
              <FormField
                control={form.control}
                name="email"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>E-mail</FormLabel>
                    <FormControl>
                      <Input type="email" placeholder="you@example.com" autoComplete="email" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="password"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Пароль</FormLabel>
                    <FormControl>
                      <Input type="password" placeholder="••••••••" autoComplete="current-password" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <Button type="submit" className="w-full min-h-[44px]" disabled={isSubmitting}>
                {isSubmitting ? "Вход…" : "Войти"}
              </Button>
            </form>
          </Form>

          <div className="mt-4 text-center text-sm">
            <Link to="/reset-password" className="text-primary hover:underline">
              Забыли пароль?
            </Link>
          </div>
          <div className="mt-2 text-center text-sm text-muted-foreground">
            Нет аккаунта?{" "}
            <Link to="/register" className="text-primary hover:underline">
              Зарегистрируйтесь
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}