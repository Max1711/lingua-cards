import { Navigate, Route, Routes, Outlet} from "react-router-dom"
import { useAuthStore } from "@/features/auth/store"
import { AppLayout } from "@/app/layouts/AppLayout"

import { LandingPage } from "@/pages/LandingPage"
import { LoginPage } from "@/pages/auth/LoginPage"
import { RegisterPage } from "@/pages/auth/RegisterPage"
import { VerifyEmailPage } from "@/pages/auth/VerifyEmailPage"
import { ResetPasswordPage } from "@/pages/auth/ResetPasswordPage"
import { OnboardingPage } from "@/pages/onboarding/OnboardingPage"
import { DashboardPage } from "@/pages/dashboard/DashboardPage"
import { SessionSetupPage } from "@/pages/session/SessionSetupPage"
import { SessionLearnPage } from "@/pages/session/SessionLearnPage"
import { SessionTestPage } from "@/pages/session/SessionTestPage"
import { SessionResultsPage } from "@/pages/session/SessionResultsPage"
import { ReviewPage } from "@/pages/review/ReviewPage"
import { DictionaryPage } from "@/pages/dictionary/DictionaryPage"
import { StatsPage } from "@/pages/stats/StatsPage"
import { SettingsPage } from "@/pages/settings/SettingsPage"
import { ReviewSessionPage } from "@/pages/review/ReviewSessionPage"
import { ReviewResultsPage } from "@/pages/review/ReviewResultsPage"

function ProtectedRoute() {
  const { isAuthenticated, isLoading } = useAuthStore()
  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-muted-foreground">Загрузка…</div>
      </div>
    )
  }
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <Outlet />
}

function PublicOnlyRoute() {
  const { isAuthenticated, isLoading } = useAuthStore()
  if (isLoading) return null
  if (isAuthenticated) return <Navigate to="/dashboard" replace />
  return <Outlet />
}

export function AppRouter() {
  return (
    <Routes>
      {/* Стартовый экран */}
      <Route path="/" element={<LandingPage />} />

      {/* Только для неавторизованных */}
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      {/* Верификация и сброс пароля доступны всем */}
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* Защищённые страницы */}
      <Route element={<ProtectedRoute />}>
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="/session/:sessionId/review" element={<ReviewSessionPage />} />
        <Route path="/session/:sessionId/review-results" element={<ReviewResultsPage />} />

        {/* Основной layout с нижней навигацией */}
        <Route element={<AppLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/dictionary" element={<DictionaryPage />} />
          <Route path="/stats" element={<StatsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>

        {/* Полноэкранные сценарии без нижней навигации */}
        <Route path="/session/new" element={<SessionSetupPage />} />
        <Route path="/session/:sessionId/learn" element={<SessionLearnPage />} />
        <Route path="/session/:sessionId/test" element={<SessionTestPage />} />
        <Route path="/session/:sessionId/results" element={<SessionResultsPage />} />
        <Route path="/review" element={<ReviewPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}