/**
 * 文件名: src/pages/Videos.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 视频库页（替换占位）。
 *   布局:
 *   - 左侧筛选栏（240px，桌面固定 / 移动端抽屉）
 *     · 排序: 最新(latest) / 最热(popular) / 字数(chars) 单选按钮组
 *     · 博主: 下拉选择（来自 /api/creators 分页响应）
 *     · 分类: 多选 Checkbox 列表（来自 /api/categories）
 *     · 仅看收藏: Checkbox（favorite=true 过滤）
 *     · 导出清单: 下载 CSV（window.open /api/export/video-list?<筛选参数>）
 *   - 右侧:
 *     · 顶部: 标题 + 结果数 + 搜索框（与 AppShell 搜索栏通过 URL q 参数同步）
 *     · 视频卡片网格: repeat(auto-fit, minmax(280px, 1fr))
 *     · 分页: 上一页 / 下一页 + 当前页 / 总页数
 *
 *   搜索模式（URL 含 q 参数）:
 *   - 调用 /api/search 而非 /api/videos，渲染 SearchResult 列表
 *   - snippet 用 <mark> 高亮（后端已注入标签，前端用 dangerouslySetInnerHTML 渲染）
 *   - 隐藏筛选栏（搜索不支持筛选）
 *
 *   TanStack Query:
 *   - useQuery 查询视频列表 / 搜索结果 / 分类 / 博主
 *   - onToggleFavorite 回调 invalidate 视频列表 query（保证「仅看收藏」过滤立即生效）
 *
 *   设计约束（impeccable product register）:
 *   - 无渐变文字 / 侧条纹 / 玻璃态 / 眉标（uppercase tracked eyebrow）
 *   - 正文对比度 ≥4.5:1；筛选栏用分隔线分隔区块，不嵌套 Card
 *   - 卡片 hover 用 transform（.card-hover）
 *   - 动画含 prefers-reduced-motion 降级
 */
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react"
import { Link, useSearchParams } from "react-router-dom"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react"
import { apiClient } from "@/lib/api"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Separator } from "@/components/ui/separator"
import { VideoCard } from "@/components/VideoCard"
import type {
  Category,
  Creator,
  PaginatedResponse,
  SearchResult,
  VideoBrief,
} from "@/lib/types"

/** 每页条数（与后端默认对齐，任务要求 24） */
const PAGE_SIZE = 24

/** 排序选项（值与后端 sort 查询参数一致） */
const SORT_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "latest", label: "最新" },
  { value: "popular", label: "最热" },
  { value: "chars", label: "字数" },
]

/** creators 下拉最大拉取条数（单次拉足，简化交互） */
const CREATORS_PAGE_SIZE = 100

/**
 * 构造导出 CSV 的查询字符串。
 * @param sort - 排序值（export 端点不识别 sort，但保留以备后端扩展）
 * @param creatorHash - 博主哈希
 * @param categoryIds - 分类 ID 列表（后端仅识别首个，但全量传递以保持前向兼容）
 * @param favorite - 仅看收藏
 * @returns 形如 "creator_hash=xxx&favorite=true" 的查询串（不含前导 ?）
 */
function buildExportParams(
  sort: string,
  creatorHash: string,
  categoryIds: number[],
  favorite: boolean,
): string {
  const params = new URLSearchParams()
  if (sort && sort !== "latest") params.set("sort", sort)
  if (creatorHash) params.set("creator_hash", creatorHash)
  if (categoryIds.length > 0) {
    // 后端 category_id 为 Optional[int]，仅识别首个；前端多选时全量传递
    categoryIds.forEach((id) => params.append("category_id", String(id)))
  }
  if (favorite) params.set("favorite", "true")
  return params.toString()
}

/**
 * 解析 URL searchParams 中的分类 ID 列表。
 * @param searchParams - URL searchParams 对象
 * @returns 去重后的数字 ID 数组
 */
function parseCategoryIds(searchParams: URLSearchParams): number[] {
  const ids = searchParams.getAll("category_id")
  const seen = new Set<number>()
  const result: number[] = []
  for (const raw of ids) {
    if (!raw) continue
    const n = Number.parseInt(raw, 10)
    if (Number.isFinite(n) && !seen.has(n)) {
      seen.add(n)
      result.push(n)
    }
  }
  return result
}

/* ============================================================ *
 * 子组件: 筛选面板（桌面侧栏与移动抽屉共用）
 * ============================================================ */

interface FilterPanelProps {
  /** 当前排序值 */
  sort: string
  /** 当前博主哈希 */
  creatorHash: string
  /** 当前选中的分类 ID 列表 */
  categoryIds: number[]
  /** 是否仅看收藏 */
  favorite: boolean
  /** 分类列表（来自 /api/categories） */
  categories: Category[] | undefined
  /** 博主列表（来自 /api/creators） */
  creators: Creator[] | undefined
  /** 博主列表是否加载中 */
  creatorsLoading: boolean
  /** 是否存在已激活的筛选条件 */
  hasActiveFilters: boolean
  /** 排序变更 */
  onSortChange: (value: string) => void
  /** 博主变更 */
  onCreatorChange: (value: string) => void
  /** 分类切换（增删单个） */
  onCategoryToggle: (id: number) => void
  /** 仅看收藏切换 */
  onFavoriteChange: (value: boolean) => void
  /** 导出清单 */
  onExport: () => void
  /** 清除全部筛选 */
  onClear: () => void
}

/**
 * 筛选面板：排序 + 博主 + 分类 + 仅看收藏 + 导出。
 * 区块之间用 Separator 分隔，不嵌套 Card（遵循设计约束）。
 */
function FilterPanel({
  sort,
  creatorHash,
  categoryIds,
  favorite,
  categories,
  creators,
  creatorsLoading,
  hasActiveFilters,
  onSortChange,
  onCreatorChange,
  onCategoryToggle,
  onFavoriteChange,
  onExport,
  onClear,
}: FilterPanelProps) {
  return (
    <div className="space-y-5 p-4">
      {/* 排序 */}
      <section className="space-y-2">
        <h2 className="text-sm font-medium text-foreground">排序</h2>
        <div
          role="radiogroup"
          aria-label="排序方式"
          className="space-y-0.5"
        >
          {SORT_OPTIONS.map((opt) => {
            const active = sort === opt.value
            return (
              <label
                key={opt.value}
                className={cn(
                  "flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors",
                  active
                    ? "bg-accent font-medium text-accent-foreground"
                    : "text-foreground hover:bg-accent/60",
                )}
              >
                <input
                  type="radio"
                  name="sort"
                  value={opt.value}
                  checked={active}
                  onChange={() => onSortChange(opt.value)}
                  className="size-4 accent-primary"
                />
                <span>{opt.label}</span>
              </label>
            )
          })}
        </div>
      </section>

      <Separator />

      {/* 博主 */}
      <section className="space-y-2">
        <h2 className="text-sm font-medium text-foreground">博主</h2>
        <select
          value={creatorHash}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            onCreatorChange(e.target.value)
          }
          aria-label="选择博主"
          className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1"
        >
          <option value="">全部博主</option>
          {creators?.map((c) => (
            <option key={c.creator_hash} value={c.creator_hash}>
              {c.nickname || "未知博主"} ({c.video_count})
            </option>
          ))}
          {creatorsLoading && <option disabled>加载中…</option>}
        </select>
      </section>

      <Separator />

      {/* 分类 */}
      <section className="space-y-2">
        <h2 className="text-sm font-medium text-foreground">分类</h2>
        {!categories || categories.length === 0 ? (
          <p className="px-2 text-xs text-muted-foreground">暂无分类</p>
        ) : (
          <div className="max-h-56 space-y-0.5 overflow-y-auto pr-1">
            {categories.map((cat) => {
              const checked = categoryIds.includes(cat.id)
              return (
                <label
                  key={cat.id}
                  className={cn(
                    "flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors",
                    checked
                      ? "bg-accent/60 text-foreground"
                      : "text-foreground hover:bg-accent/50",
                  )}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onCategoryToggle(cat.id)}
                    className="size-4 rounded accent-primary"
                  />
                  <span
                    className="size-2 shrink-0 rounded-full"
                    style={{ backgroundColor: cat.color || "#6b7280" }}
                    aria-hidden="true"
                  />
                  <span className="flex-1 truncate">{cat.name}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {cat.video_count}
                  </span>
                </label>
              )
            })}
          </div>
        )}
      </section>

      <Separator />

      {/* 仅看收藏 */}
      <section>
        <label className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm text-foreground hover:bg-accent/60">
          <input
            type="checkbox"
            checked={favorite}
            onChange={(e: ChangeEvent<HTMLInputElement>) =>
              onFavoriteChange(e.target.checked)
            }
            className="size-4 rounded accent-primary"
          />
          <span>仅看收藏</span>
        </label>
      </section>

      <Separator />

      {/* 导出 + 清除 */}
      <div className="space-y-2">
        <Button
          type="button"
          variant="outline"
          className="w-full"
          onClick={onExport}
        >
          <Download className="size-4" aria-hidden="true" />
          导出清单
        </Button>
        {hasActiveFilters && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="w-full text-muted-foreground"
            onClick={onClear}
          >
            清除筛选
          </Button>
        )}
      </div>
    </div>
  )
}

/* ============================================================ *
 * 子组件: 视频网格
 * ============================================================ */

interface VideoGridProps {
  items: VideoBrief[]
  onToggleFavorite: (id: string, current: boolean) => void
}

/** 视频卡片网格：repeat(auto-fit, minmax(280px, 1fr))。 */
function VideoGrid({ items, onToggleFavorite }: VideoGridProps) {
  return (
    <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(280px,1fr))]">
      {items.map((video) => (
        <VideoCard
          key={video.aweme_id}
          video={video}
          onToggleFavorite={onToggleFavorite}
        />
      ))}
    </div>
  )
}

/* ============================================================ *
 * 子组件: 搜索结果列表
 * ============================================================ */

interface SearchResultsListProps {
  items: SearchResult[]
}

/**
 * 搜索结果列表：每项为可点击卡片，跳转到视频详情。
 * snippet 用 dangerouslySetInnerHTML 渲染（后端已注入 <mark> 高亮标签）。
 */
function SearchResultsList({ items }: SearchResultsListProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {items.map((r) => (
        <Link
          key={r.aweme_id}
          to={`/videos/${r.aweme_id}`}
          className="card-hover block rounded-lg border bg-card p-4 text-card-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        >
          <h3 className="line-clamp-1 text-sm font-medium">
            {r.title || "无标题"}
          </h3>
          {r.snippet && (
            <p
              className="mt-2 line-clamp-3 text-sm text-foreground/80"
              // 后端 snippet 已用 FTS5 snippet() 注入 <mark> 标签，可安全渲染；
              // <mark> 的背景与颜色由 index.css 全局规则统一处理
              dangerouslySetInnerHTML={{ __html: r.snippet }}
            />
          )}
          <div className="mt-2 text-xs text-muted-foreground">
            {r.nickname || "未知博主"}
          </div>
        </Link>
      ))}
    </div>
  )
}

/* ============================================================ *
 * 子组件: 骨架屏 / 空状态 / 错误状态
 * ============================================================ */

/** 视频网格加载骨架（12 个占位卡片）。 */
function GridSkeleton() {
  return (
    <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(280px,1fr))]">
      {Array.from({ length: 12 }).map((_, i) => (
        <div
          key={i}
          className="overflow-hidden rounded-lg border bg-card"
          aria-hidden="true"
        >
          <div className="aspect-video animate-pulse bg-muted" />
          <div className="space-y-2 p-3">
            <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
            <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
            <div className="h-3 w-1/3 animate-pulse rounded bg-muted" />
          </div>
        </div>
      ))}
    </div>
  )
}

/** 搜索结果加载骨架（6 条占位）。 */
function SearchSkeleton() {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {Array.from({ length: 6 }).map((_, i) => (
        <div
          key={i}
          className="rounded-lg border bg-card p-4"
          aria-hidden="true"
        >
          <div className="h-4 w-2/3 animate-pulse rounded bg-muted" />
          <div className="mt-3 h-3 w-full animate-pulse rounded bg-muted" />
          <div className="mt-1.5 h-3 w-4/5 animate-pulse rounded bg-muted" />
          <div className="mt-3 h-3 w-1/4 animate-pulse rounded bg-muted" />
        </div>
      ))}
    </div>
  )
}

interface EmptyStateProps {
  /** 是否为搜索模式（决定文案与图标） */
  isSearchMode: boolean
  /** 搜索关键词（仅搜索模式有效） */
  q: string
  /** 是否存在激活的筛选条件 */
  hasActiveFilters: boolean
  /** 清除搜索 / 筛选回调 */
  onClear: () => void
}

/** 空状态：无视频或无搜索结果。 */
function EmptyState({
  isSearchMode,
  q,
  hasActiveFilters,
  onClear,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <Search
        className="size-10 text-muted-foreground/50"
        aria-hidden="true"
      />
      <p className="mt-4 text-sm font-medium text-foreground">
        {isSearchMode
          ? `未找到包含「${q}」的视频`
          : hasActiveFilters
            ? "没有符合筛选条件的视频"
            : "暂无视频"}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">
        {isSearchMode
          ? "试试更换关键词或检查拼写"
          : hasActiveFilters
            ? "可以尝试调整筛选条件或清除筛选"
            : "抓取视频后会自动出现在这里"}
      </p>
      {(hasActiveFilters || isSearchMode) && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-5"
          onClick={onClear}
        >
          {isSearchMode ? "退出搜索" : "清除筛选"}
        </Button>
      )}
    </div>
  )
}

/** 错误状态：加载失败。 */
function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <p className="text-sm font-medium text-foreground">加载失败</p>
      <p className="mt-1 max-w-md text-xs text-muted-foreground">{message}</p>
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="mt-5"
        onClick={onRetry}
      >
        重试
      </Button>
    </div>
  )
}

/* ============================================================ *
 * 子组件: 分页
 * ============================================================ */

interface PaginationProps {
  /** 当前页码（1-based） */
  page: number
  /** 总页数 */
  totalPages: number
  /** 总条数（用于辅助信息） */
  total: number
  /** 翻页回调 */
  onPageChange: (page: number) => void
}

/**
 * 简单分页：上一页 / 下一页 + 当前页 / 总页数。
 * 任务要求「简单实现」，未做页码跳转。
 */
function Pagination({
  page,
  totalPages,
  total,
  onPageChange,
}: PaginationProps) {
  if (total === 0) return null
  const canPrev = page > 1
  const canNext = page < totalPages

  return (
    <nav
      className="mt-8 flex items-center justify-center gap-4"
      aria-label="分页"
    >
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={!canPrev}
        onClick={() => onPageChange(page - 1)}
        aria-label="上一页"
      >
        <ChevronLeft className="size-4" aria-hidden="true" />
        上一页
      </Button>
      <span className="text-sm text-muted-foreground">
        第 <span className="font-medium text-foreground">{page}</span> /{" "}
        {totalPages} 页
      </span>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={!canNext}
        onClick={() => onPageChange(page + 1)}
        aria-label="下一页"
      >
        下一页
        <ChevronRight className="size-4" aria-hidden="true" />
      </Button>
    </nav>
  )
}

/* ============================================================ *
 * 主组件: 视频库页
 * ============================================================ */

/**
 * 视频库页：筛选栏 + 视频网格 + 搜索 + 分页 + 导出。
 * 所有筛选状态以 URL searchParams 为单一来源，便于分享与回退。
 */
export function Videos() {
  const [searchParams, setSearchParams] = useSearchParams()
  const queryClient = useQueryClient()

  /* ---- 从 URL 读取状态 ---- */
  const q = searchParams.get("q") ?? ""
  const isSearchMode = q.trim().length > 0
  const page = Math.max(1, Number.parseInt(searchParams.get("page") ?? "1", 10) || 1)
  const sort = searchParams.get("sort") ?? "latest"
  const creatorHash = searchParams.get("creator_hash") ?? ""
  const categoryIds = useMemo(() => parseCategoryIds(searchParams), [searchParams])
  const favorite = searchParams.get("favorite") === "true"

  const hasActiveFilters =
    sort !== "latest" ||
    creatorHash !== "" ||
    categoryIds.length > 0 ||
    favorite

  /* ---- 搜索框本地状态（与 URL q 双向同步，带 debounce） ---- */
  const [searchInput, setSearchInput] = useState(q)
  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // URL q 变化时（如从 AppShell 搜索）回填本地输入
  useEffect(() => {
    setSearchInput(q)
  }, [q])

  /** 提交搜索：写入 URL q 参数并重置到第 1 页 */
  const commitSearch = (value: string) => {
    const trimmed = value.trim()
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (trimmed) next.set("q", trimmed)
        else next.delete("q")
        next.delete("page")
        return next
      },
      { replace: true },
    )
  }

  const handleSearchChange = (value: string) => {
    setSearchInput(value)
    if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
    searchTimerRef.current = setTimeout(() => commitSearch(value), 400)
  }

  const handleSearchKeyDown = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
      commitSearch(searchInput)
    }
  }

  const clearSearch = () => {
    setSearchInput("")
    if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
    commitSearch("")
  }

  useEffect(() => {
    return () => {
      if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
    }
  }, [])

  /* ---- 移动端筛选抽屉 ---- */
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false)

  /* ---- TanStack Query: 分类列表 ---- */
  const { data: categories } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => {
      const res = await apiClient.get<Category[]>("/categories")
      return res.data
    },
    staleTime: 5 * 60 * 1000,
  })

  /* ---- TanStack Query: 博主列表（分页响应，单次拉取 100 条） ---- */
  const { data: creatorsData, isLoading: creatorsLoading } = useQuery({
    queryKey: ["creators", "list", CREATORS_PAGE_SIZE],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<Creator>>("/creators", {
        params: { page: 1, page_size: CREATORS_PAGE_SIZE },
      })
      return res.data
    },
    staleTime: 5 * 60 * 1000,
  })
  const creators = creatorsData?.items

  /* ---- TanStack Query: 视频列表（非搜索模式启用） ---- */
  const videosQuery = useQuery({
    queryKey: [
      "videos",
      { page, sort, creatorHash, categoryIds, favorite },
    ],
    queryFn: async () => {
      const params: Record<string, unknown> = {
        page,
        page_size: PAGE_SIZE,
        sort,
      }
      if (creatorHash) params.creator_hash = creatorHash
      if (categoryIds.length > 0) {
        // 后端 category_id 为 Optional[int]，仅识别首个；
        // 前端多选时全量传递，后端取首个生效（前向兼容未来 List[int]）
        params.category_id = categoryIds
      }
      if (favorite) params.favorite = true
      const res = await apiClient.get<PaginatedResponse<VideoBrief>>("/videos", {
        params,
      })
      return res.data
    },
    enabled: !isSearchMode,
  })

  /* ---- TanStack Query: 全文搜索（搜索模式启用） ---- */
  const searchQuery = useQuery({
    queryKey: ["search", { q, page }],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<SearchResult>>("/search", {
        params: { q, page, page_size: PAGE_SIZE },
      })
      return res.data
    },
    enabled: isSearchMode,
  })

  /* ---- 当前展示的数据 ---- */
  const activeQuery = isSearchMode ? searchQuery : videosQuery
  const data = activeQuery.data
  const isLoading = activeQuery.isLoading || activeQuery.isFetching
  const error = activeQuery.error
  const total = data?.total ?? 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  /* ---- 翻页 / 筛选变更时滚动到顶部 ---- */
  useEffect(() => {
    const main = document.querySelector("main")
    main?.scrollTo({ top: 0 })
  }, [page, q, sort, creatorHash, categoryIds, favorite])

  /* ---- 筛选变更处理器：写入 URL 并重置到第 1 页 ---- */
  const updateParam = (key: string, value: string | null) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (value === null || value === "") next.delete(key)
        else next.set(key, value)
        next.delete("page")
        return next
      },
      { replace: true },
    )
  }

  const handleSortChange = (value: string) =>
    updateParam("sort", value === "latest" ? null : value)

  const handleCreatorChange = (value: string) =>
    updateParam("creator_hash", value || null)

  const handleFavoriteChange = (checked: boolean) =>
    updateParam("favorite", checked ? "true" : null)

  const handleCategoryToggle = (id: number) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        const current = parseCategoryIds(next)
        const nextSet = new Set(current)
        if (nextSet.has(id)) nextSet.delete(id)
        else nextSet.add(id)
        next.delete("category_id")
        // 保持稳定的顺序：按数值升序
        Array.from(nextSet)
          .sort((a, b) => a - b)
          .forEach((cid) => next.append("category_id", String(cid)))
        next.delete("page")
        return next
      },
      { replace: true },
    )
  }

  const handleClearFilters = () => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.delete("sort")
        next.delete("creator_hash")
        next.delete("category_id")
        next.delete("favorite")
        next.delete("page")
        return next
      },
      { replace: true },
    )
  }

  /* ---- 翻页 ---- */
  const goToPage = (newPage: number) => {
    const clamped = Math.max(1, Math.min(totalPages, newPage))
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (clamped <= 1) next.delete("page")
        else next.set("page", String(clamped))
        return next
      },
      { replace: false },
    )
  }

  /* ---- 导出 CSV ---- */
  const handleExport = () => {
    const qs = buildExportParams(sort, creatorHash, categoryIds, favorite)
    window.open(`/api/export/video-list${qs ? "?" + qs : ""}`)
  }

  /* ---- 收藏切换回调：invalidate 视频列表（保证「仅看收藏」过滤立即生效） ---- */
  const handleToggleFavorite = (_id: string, _current: boolean) => {
    // 仅 invalidate 非搜索模式的视频列表（搜索结果无 is_favorite 字段）
    if (!isSearchMode) {
      queryClient.invalidateQueries({ queryKey: ["videos"] })
    }
  }

  /* ---- 移动端筛选抽屉关闭 ---- */
  const closeMobileFilters = () => setMobileFiltersOpen(false)

  /* ---- 渲染筛选面板的公共 props ---- */
  const filterPanelProps: FilterPanelProps = {
    sort,
    creatorHash,
    categoryIds,
    favorite,
    categories,
    creators,
    creatorsLoading,
    hasActiveFilters,
    onSortChange: handleSortChange,
    onCreatorChange: handleCreatorChange,
    onCategoryToggle: handleCategoryToggle,
    onFavoriteChange: handleFavoriteChange,
    onExport: handleExport,
    onClear: handleClearFilters,
  }

  return (
    <div className="flex">
      {/* 桌面侧栏：240px，sticky 跟随 AppShell main 滚动容器 */}
      {!isSearchMode && (
        <aside className="sticky top-0 hidden h-[calc(100vh-3.5rem)] w-60 shrink-0 overflow-y-auto border-r bg-surface md:block">
          <FilterPanel {...filterPanelProps} />
        </aside>
      )}

      {/* 主内容区 */}
      <div className="min-w-0 flex-1">
        {/* 顶部：标题 + 结果数 + 搜索框 */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b px-6 py-4">
          <div className="min-w-0">
            <h1 className="text-lg font-semibold tracking-tight">
              {isSearchMode ? "搜索结果" : "视频库"}
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              {isSearchMode ? (
                <>
                  搜索「
                  <span className="font-medium text-foreground">{q}</span>」
                  共 <span className="font-medium text-foreground">{total}</span>{" "}
                  条结果
                </>
              ) : (
                <>
                  共 <span className="font-medium text-foreground">{total}</span>{" "}
                  个视频
                </>
              )}
            </p>
          </div>

          {/* 搜索框：与 AppShell 搜索栏通过 URL q 参数双向同步 */}
          <div className="relative w-full max-w-xs">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              value={searchInput}
              onChange={(e: ChangeEvent<HTMLInputElement>) =>
                handleSearchChange(e.target.value)
              }
              onKeyDown={handleSearchKeyDown}
              placeholder="搜索视频标题或口播稿…"
              aria-label="搜索视频"
              className="pl-9"
            />
            {isSearchMode && (
              <button
                type="button"
                onClick={clearSearch}
                aria-label="清除搜索"
                className="absolute right-2 top-1/2 inline-flex size-6 -translate-y-1/2 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="size-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        {/* 移动端筛选入口（仅非搜索模式） */}
        {!isSearchMode && (
          <div className="border-b px-4 py-2 md:hidden">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setMobileFiltersOpen(true)}
            >
              <SlidersHorizontal className="size-4" aria-hidden="true" />
              筛选
              {hasActiveFilters && (
                <span className="ml-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-medium text-primary-foreground">
                  {categoryIds.length +
                    (creatorHash ? 1 : 0) +
                    (favorite ? 1 : 0) +
                    (sort !== "latest" ? 1 : 0)}
                </span>
              )}
            </Button>
          </div>
        )}

        {/* 内容区 */}
        <div className="p-6">
          {isLoading ? (
            isSearchMode ? (
              <SearchSkeleton />
            ) : (
              <GridSkeleton />
            )
          ) : error ? (
            <ErrorState
              message={error instanceof Error ? error.message : "未知错误"}
              onRetry={() => activeQuery.refetch()}
            />
          ) : data && data.items.length > 0 ? (
            <>
              {isSearchMode ? (
                <SearchResultsList items={data.items as SearchResult[]} />
              ) : (
                <VideoGrid
                  items={data.items as VideoBrief[]}
                  onToggleFavorite={handleToggleFavorite}
                />
              )}
              <Pagination
                page={page}
                totalPages={totalPages}
                total={total}
                onPageChange={goToPage}
              />
            </>
          ) : (
            <EmptyState
              isSearchMode={isSearchMode}
              q={q}
              hasActiveFilters={hasActiveFilters}
              onClear={isSearchMode ? clearSearch : handleClearFilters}
            />
          )}
        </div>
      </div>

      {/* 移动端筛选抽屉 */}
      {mobileFiltersOpen && !isSearchMode && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div
            className="absolute inset-0 bg-foreground/20"
            onClick={closeMobileFilters}
            aria-hidden="true"
          />
          <aside className="absolute left-0 top-0 flex h-full w-72 max-w-[85vw] flex-col bg-surface shadow-lg">
            <div className="flex items-center justify-between border-b px-4 py-3">
              <span className="text-sm font-semibold text-foreground">筛选</span>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={closeMobileFilters}
                aria-label="关闭筛选"
              >
                <X className="size-4" aria-hidden="true" />
              </Button>
            </div>
            <div className="flex-1 overflow-y-auto">
              <FilterPanel
                {...filterPanelProps}
                onExport={() => {
                  closeMobileFilters()
                  handleExport()
                }}
              />
            </div>
          </aside>
        </div>
      )}
    </div>
  )
}

export default Videos
