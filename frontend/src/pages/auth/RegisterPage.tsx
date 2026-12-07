import { useState } from "react"
import { Link } from "react-router-dom"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { z } from "zod"
import { toast } from "sonner"
import { MailCheck } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Form, FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { authApi } from "@/features/auth/api"

const registerSchema = z
  .object({
    email: z.string().email("Неверный формат e-mail"),
    password: z.string().min(8, "Пароль должен быть не короче 8 символов"),
    password_confirm: z.string(),
    accept_terms: z.boolean().refine((v) => v === true, {
      message: "Необходимо согласиться с условиями",
    }),
    email_notifications: z.boolean().optional(),
  })
  .refine((d) => d.password === d.password_confirm, {
    message: "Пароли не совпадают",
    path: ["password_confirm"],
  })

type RegisterForm = z.infer<typeof registerSchema>

export function RegisterPage() {
  const [isRegistered, setIsRegistered] = useState(false)
  const [debugLink, setDebugLink] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const form = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      email: "",
      password: "",
      password_confirm: "",
      accept_terms: false,
      email_notifications: true,
    },
  })

  const onSubmit = async (values: RegisterForm) => {
    setIsSubmitting(true)
    try {
      const res = await authApi.register({
        email: values.email,
        password: values.password,
        password_confirm: values.password_confirm,
        accept_terms: values.accept_terms,
        email_notifications: values.email_notifications ?? true,
      })
      if (res.debug_verify_link) {
        const url = new URL(res.debug_verify_link)
        setDebugLink(url.pathname + url.search)
      }
      setIsRegistered(true)
    } catch {
      toast.error("Не удалось зарегистрироваться. Возможно, e-mail уже занят.")
    } finally {
      setIsSubmitting(false)
    }
  }

  // Экран «Проверьте почту» (Сценарий 1, шаг 3.b)
  if (isRegistered) {
    return (
      <div className="flex min-h-screen items-center justify-center px-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <MailCheck className="mb-2 h-10 w-10 text-primary" />
            <CardTitle className="text-2xl">Проверьте почту</CardTitle>
            <CardDescription>
              Мы отправили письмо для подтверждения. Нажмите на ссылку в нём, чтобы активировать аккаунт.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {debugLink && (
              <div className="rounded-md border border-dashed p-3 text-sm">
                <p className="mb-2 text-muted-foreground">
                  Локальная разработка (вместо реального письма):
                </p>
                <Link to={debugLink} className="break-all text-primary hover:underline">
                  Перейти к верификации →
                </Link>
              </div>
            )}
            <div className="mt-4 text-center text-sm text-muted-foreground">
              <Link to="/login" className="text-primary hover:underline">Вернуться ко входу</Link>
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  // Форма регистрации (Сценарий 1, шаг 2)
  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-8">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-2xl">Регистрация</CardTitle>
          <CardDescription>Создайте аккаунт, чтобы начать изучать слова</CardDescription>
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
                      <Input type="password" placeholder="Минимум 8 символов" autoComplete="new-password" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="password_confirm"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Подтверждение пароля</FormLabel>
                    <FormControl>
                      <Input type="password" placeholder="Повторите пароль" autoComplete="new-password" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="accept_terms"
                render={({ field }) => (
                  <FormItem className="flex flex-row items-start space-x-3 space-y-0">
                    <FormControl>
                      <Checkbox checked={field.value} onCheckedChange={field.onChange} />
                    </FormControl>
                    <div className="space-y-1 leading-snug">
                      <FormLabel className="text-sm font-normal">
                        Согласен с <Link to="/terms" className="underline">условиями использования</Link>{" "}
                        и <Link to="/privacy" className="underline">политикой приватности</Link> *
                      </FormLabel>
                      <FormMessage />
                    </div>
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="email_notifications"
                render={({ field }) => (
                  <FormItem className="flex flex-row items-start space-x-3 space-y-0">
                    <FormControl>
                      <Checkbox checked={field.value} onCheckedChange={field.onChange} />
                    </FormControl>
                    <div className="space-y-1 leading-snug">
                      <FormLabel className="text-sm font-normal">Получать e-mail-напоминания</FormLabel>
                      <FormDescription>Напоминания о повторении слов</FormDescription>
                    </div>
                  </FormItem>
                )}
              />
              <Button type="submit" className="w-full min-h-[44px]" disabled={isSubmitting}>
                {isSubmitting ? "Создание…" : "Создать аккаунт"}
              </Button>
            </form>
          </Form>

          <div className="mt-4 text-center text-sm text-muted-foreground">
            Уже есть аккаунт?{" "}
            <Link to="/login" className="text-primary hover:underline">Войти</Link>
          </div>
        </CardContent>
      </Card>
    </div>
  )
} 