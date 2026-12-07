import { NavLink, Outlet } from "react-router-dom"
import { Home, BookOpen, BarChart3, Settings } from "lucide-react"
import { cn } from "@/lib/utils"   // <-- ПУТЬ ПО МЕСТУ НАХОЖДЕНИЯ utils.ts

const navItems = [
  { to: "/dashboard", label: "Главная", icon: Home },
  { to: "/dictionary", label: "Словарь", icon: BookOpen },
  { to: "/stats", label: "Статистика", icon: BarChart3 },
  { to: "/settings", label: "Настройки", icon: Settings },
]

export function AppLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      {/* Контент страницы */}
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-24 pt-6">
        <Outlet />
      </main>

      {/* Нижняя навигация (мобильные), фиксированная внизу */}
      <nav className="fixed inset-x-0 bottom-0 z-50 border-t bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80">
        <div className="mx-auto flex max-w-3xl items-center justify-around">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cn(
                  "flex min-h-[44px] min-w-[44px] flex-col items-center justify-center gap-0.5 px-3 py-2 text-xs transition-colors",
                  isActive
                    ? "text-primary"
                    : "text-muted-foreground hover:text-foreground"
                )
              }
            >
              <item.icon className="h-5 w-5" aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  )
}