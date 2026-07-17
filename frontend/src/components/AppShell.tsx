/**
 * 文件名: src/components/AppShell.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 应用骨架布局。
 *   - 左侧导航栏 240px（桌面固定 / 移动端抽屉）：概览/博主/视频库/分类管理
 *   - 顶部搜索栏：debounce 300ms，回车或停止输入后跳转 /videos?q=关键词
 *   - 主内容区：Outlet 渲染子路由
 *   - 响应式：lg 以上固定侧栏；以下汉堡菜单
 *   - 选中态用背景色变化（非 border-left 条纹）
 *   - 设计约束：无渐变文字、无侧条纹、无玻璃态
 */
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type ChangeEvent,
  type KeyboardEvent,
} from "react"
import { NavLink, Outlet, useNavigate, useSearchParams } from "react-router-dom"
import {
  LayoutDashboard,
  Users,
  Video,
  Tags,
  Search,
  Menu,
  X,
  Clapperboard,
} from "lucide-react"
import { cn } from "@/lib/utils"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"

/** 导航项配置 */
interface NavItem {
  to: string
  label: string
  icon: ComponentType<{ className?: string }>
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "概览", icon: LayoutDashboard },
  { to: "/creators", label: "博主", icon: Users },
  { to: "/videos", label: "视频库", icon: Video },
  { to: "/categories", label: "分类管理", icon: Tags },
]

/**
 * 顶部搜索栏：debounce 300ms 后跳转 /videos?q=关键词。
 * 从当前 URL 的 q 参数回填初始值，保持状态一致。
 */
function SearchBar() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [keyword, setKeyword] = useState(searchParams.get("q") ?? "")
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // URL q 参数变化时同步输入框（如从其他页面回来）
  useEffect(() => {
    setKeyword(searchParams.get("q") ?? "")
  }, [searchParams])

  /** 触发搜索跳转 */
  const commitSearch = useCallback(
    (value: string) => {
      const trimmed = value.trim()
      navigate(trimmed ? `/videos?q=${encodeURIComponent(trimmed)}` : "/videos")
    },
    [navigate],
  )

  /** 输入变更：防抖 300ms */
  const handleChange = (e: ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value
    setKeyword(value)
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => commitSearch(value), 300)
  }

  /** 回车立即提交 */
  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      if (timerRef.current) clearTimeout(timerRef.current)
      commitSearch(keyword)
    }
  }

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])

  return (
    <div className="relative w-full max-w-md">
      <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
      <Input
        type="search"
        value={keyword}
        onChange={handleChange}
        onKeyDown={handleKeyDown}
        placeholder="搜索视频标题或口播稿内容…"
        aria-label="搜索"
        className="pl-9"
      />
    </div>
  )
}

/** 侧边导航内容（桌面与移动抽屉共用） */
function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      {/* 品牌区：克制，无渐变 */}
      <div className="flex h-14 items-center gap-2 px-5">
        <Clapperboard className="size-5 text-primary" />
        <span className="text-sm font-semibold tracking-tight">
          抖音视频库
        </span>
      </div>

      {/* 导航项：选中用背景色变化，不用 border-left */}
      <nav className="flex-1 space-y-1 px-3 py-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
                )
              }
            >
              <Icon className="size-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          )
        })}
      </nav>

      {/* 底部留白区，可后续放版本信息 */}
      <div className="px-5 py-4 text-xs text-muted-foreground">
        MediaCrawler2Script
      </div>
    </div>
  )
}

/**
 * 应用骨架：左侧导航 + 顶部搜索 + 主内容区。
 * 桌面（lg+）固定侧栏 240px；移动端汉堡菜单抽屉。
 */
export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)

  /** 移动端选中后关闭抽屉 */
  const closeMobile = useCallback(() => setMobileOpen(false), [])

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* 桌面侧栏：lg 及以上固定显示 */}
      <aside className="hidden w-60 shrink-0 border-r bg-surface lg:block">
        <SidebarContent />
      </aside>

      {/* 移动端抽屉：lg 以下覆盖式 */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          {/* 遮罩 */}
          <div
            className="absolute inset-0 bg-foreground/20"
            onClick={closeMobile}
            aria-hidden="true"
          />
          {/* 抽屉面板 */}
          <aside className="absolute left-0 top-0 h-full w-64 border-r bg-surface shadow-lg">
            <div className="flex justify-end p-2">
              <Button
                variant="ghost"
                size="icon"
                onClick={closeMobile}
                aria-label="关闭菜单"
              >
                <X className="size-4" />
              </Button>
            </div>
            <SidebarContent onNavigate={closeMobile} />
          </aside>
        </div>
      )}

      {/* 主区域：顶部搜索 + 主内容 */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b bg-surface px-4 lg:px-6">
          {/* 移动端汉堡按钮 */}
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="打开菜单"
          >
            <Menu className="size-5" />
          </Button>
          <SearchBar />
        </header>

        {/* 主内容区：可滚动 */}
        <main className="flex-1 overflow-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export default AppShell
