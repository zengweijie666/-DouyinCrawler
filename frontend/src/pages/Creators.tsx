/**
 * 文件名: src/pages/Creators.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 博主列表页。
 *   - 调 GET /api/creators?page=X&page_size=20
 *   - 卡片网格：repeat(auto-fill, minmax(280px, 1fr))
 *   - 卡片：圆形头像（avatar_url 失败回退首字母占位）+ 昵称 + 视频数 + 总点赞 + 右侧箭头
 *   - 点击卡片跳转 /creators/{creator_hash}
 *   - 分页：上一页/下一页（total > page_size 时显示）
 *   - 加载/错误/空态均不崩溃
 *   - 博主卡片采用横向紧凑布局，与视频卡片视觉区分（非统一网格）
 *   - 顶部添加博主抓取入口：POST /api/crawl/creator + 轮询 status 展示进度
 */
import { useEffect, useState, type KeyboardEvent } from "react"
import { useNavigate } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Check,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  LoaderCircle,
  TriangleAlert,
} from "lucide-react"
import { apiClient, QUERY_STALE_TIME, CRAWL_STATUS_GC_TIME } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { formatCount } from "@/lib/utils"
import type { Creator, CrawlTask, PaginatedResponse } from "@/lib/types"

/** 单页大小：固定 20 */
const PAGE_SIZE = 20

/** 把 TanStack Query 的 unknown error 转为可读字符串 */
function errMsg(err: unknown): string {
  if (err instanceof Error) return err.message
  if (typeof err === "string") return err
  return "未知错误"
}

/** 博主卡片：横向布局，头像 + 信息 + 箭头 */
function CreatorCard({ creator }: { creator: Creator }) {
  const navigate = useNavigate()
  // avatar_url 可能为空或防盗链失败，使用首字母占位
  const [avatarError, setAvatarError] = useState(false)
  const initial = (creator.nickname?.[0] ?? "?").toUpperCase()
  const target = `/creators/${creator.creator_hash}`

  const go = () => navigate(target)

  const handleKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault()
      go()
    }
  }

  return (
    <div
      role="link"
      tabIndex={0}
      onClick={go}
      onKeyDown={handleKeyDown}
      className="card-hover flex cursor-pointer items-center gap-3 rounded-lg border bg-card p-4"
      aria-label={`查看博主：${creator.nickname}`}
    >
      {/* 圆形头像 48px */}
      <div className="size-12 shrink-0 overflow-hidden rounded-full bg-muted">
        {!avatarError && creator.avatar_url ? (
          <img
            src={creator.avatar_url}
            alt={creator.nickname || "博主头像"}
            loading="lazy"
            onError={() => setAvatarError(true)}
            className="size-full object-cover"
          />
        ) : (
          <div className="flex size-full items-center justify-center bg-accent text-base font-medium text-accent-foreground">
            {initial}
          </div>
        )}
      </div>
      {/* 信息：昵称 + 统计 */}
      <div className="min-w-0 flex-1">
        <h3 className="truncate text-sm font-medium text-foreground">
          {creator.nickname || "未知博主"}
        </h3>
        <div className="mt-1 flex items-center gap-3 text-xs text-muted-foreground">
          <span>
            <span className="tabular-nums text-foreground">
              {creator.video_count}
            </span>{" "}
            视频
          </span>
          <span>
            <span className="tabular-nums text-foreground">
              {formatCount(creator.total_liked_count)}
            </span>{" "}
            获赞
          </span>
        </div>
      </div>
      {/* 右侧箭头作为「查看」视觉提示，避免按钮嵌套 */}
      <ChevronRight
        className="size-4 shrink-0 text-muted-foreground"
        aria-hidden="true"
      />
    </div>
  )
}

/** 博主卡片骨架 */
function CreatorSkeleton() {
  return (
    <div className="flex items-center gap-3 rounded-lg border bg-card p-4">
      <div className="size-12 shrink-0 animate-pulse rounded-full bg-muted" />
      <div className="flex-1 space-y-2">
        <div className="h-4 w-1/2 animate-pulse rounded bg-muted" />
        <div className="h-3 w-2/3 animate-pulse rounded bg-muted" />
      </div>
    </div>
  )
}

/**
 * 添加博主抓取入口。
 * @returns 横向表单 + 进度展示（运行中/完成/失败/中断）
 *
 * 核心逻辑：
 *   1. 输入 URL → 前端预校验（非空 + 含 douyin.com 或以 MS4wLjABAAAA 开头）
 *   2. POST /api/crawl/creator 提交任务，成功后清空输入框并启动轮询
 *   3. useQuery 轮询 GET /api/crawl/status/{task_id}，运行中每 3s 刷新
 *   4. 完成后 invalidate 博主列表查询，3 秒后清空 activeTaskId
 *   5. 错误按状态码归一化：400 链接无效 / 409 已有任务运行 / 其他通用错误
 */
function AddCreatorBar() {
  const queryClient = useQueryClient()
  const [crawlUrl, setCrawlUrl] = useState("")
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null)
  const [crawlError, setCrawlError] = useState<string | null>(null)

  /**
   * 组件挂载时检查是否有运行中的任务，自动恢复轮询。
   * 核心逻辑：GET /crawl/tasks 查询最近任务，找到 status==="running" 的任务则恢复 activeTaskId。
   * 解决问题：切换导航栏导致组件卸载、useState 状态丢失，回到博主页后进度消失（后端 subprocess 仍在运行）。
   */
  useEffect(() => {
    let cancelled = false
    apiClient
      .get<CrawlTask[]>("/crawl/tasks")
      .then((res) => {
        if (cancelled) return
        const running = res.data.find((t) => t.status === "running")
        if (running) {
          setActiveTaskId(running.task_id)
        }
      })
      .catch(() => {
        // 忽略错误，不影响页面渲染
      })
    return () => {
      cancelled = true
    }
  }, [])

  /** 提交抓取任务：POST /crawl/creator，成功后记录 task_id 以启动轮询 */
  const crawlMutation = useMutation({
    mutationFn: async (vars: { url: string }) => {
      const res = await apiClient.post<{ task_id: string }>("/crawl/creator", vars)
      return res.data
    },
    onSuccess: (data) => {
      setActiveTaskId(data.task_id)
      setCrawlError(null)
      setCrawlUrl("")
    },
    onError: (err: unknown) => {
      // api.ts 拦截器在 error 上挂了 status 字段
      const status = (err as { status?: number }).status
      if (status === 400) {
        setCrawlError("无法解析博主链接，请检查 URL 格式")
      } else if (status === 409) {
        setCrawlError("已有抓取任务运行中，请等待完成")
      } else {
        setCrawlError(err instanceof Error ? err.message : "抓取请求失败")
      }
    },
  })

  /** 轮询任务状态：仅当 activeTaskId 存在时启用；运行中每 3s 轮询，其余停止 */
  const statusQuery = useQuery({
    queryKey: ["crawl-status", activeTaskId],
    queryFn: async () => {
      const res = await apiClient.get<CrawlTask>(`/crawl/status/${activeTaskId}`)
      return res.data
    },
    enabled: !!activeTaskId,
    refetchInterval: (query) => {
      const data = query.state.data
      return data?.status === "running" ? 3000 : false
    },
    gcTime: CRAWL_STATUS_GC_TIME,
  })

  const task = statusQuery.data

  /**
   * 完成态副作用：刷新博主列表 + 3 秒后清空 activeTaskId。
   * 依赖 task.status 与 task.task_id，状态切到 done 时触发一次。
   */
  useEffect(() => {
    if (!task || task.status !== "done") return
    queryClient.invalidateQueries({ queryKey: ["creators"] })
    const timer = setTimeout(() => setActiveTaskId(null), 3000)
    return () => clearTimeout(timer)
  }, [task?.status, task?.task_id, queryClient])

  /**
   * 提交表单：预校验 URL → 触发 mutation。
   * 校验规则：非空 且（包含 "douyin.com" 或以 "MS4wLjABAAAA" 开头）。
   */
  const handleSubmit = () => {
    const url = crawlUrl.trim()
    if (
      !url ||
      (!url.includes("douyin.com") && !url.startsWith("MS4wLjABAAAA"))
    ) {
      setCrawlError("请输入有效的抖音博主主页链接")
      return
    }
    crawlMutation.mutate({ url })
  }

  const isRunning = !!activeTaskId && task?.status === "running"
  const buttonDisabled = crawlMutation.isPending || isRunning
  const buttonText = buttonDisabled ? "抓取中…" : "开始抓取"

  return (
    <div className="mb-6 border-b pb-4">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!buttonDisabled) handleSubmit()
        }}
        className="flex flex-col gap-2 sm:flex-row sm:items-center"
      >
        <Input
          value={crawlUrl}
          onChange={(e) => setCrawlUrl(e.target.value)}
          placeholder="粘贴抖音博主主页链接"
          className="flex-1"
          disabled={buttonDisabled}
          aria-label="抖音博主主页链接"
        />
        <Button
          type="submit"
          disabled={buttonDisabled}
          className="shrink-0"
        >
          {buttonDisabled && (
            <LoaderCircle className="h-4 w-4 animate-spin" />
          )}
          {buttonText}
        </Button>
      </form>
      <p className="mt-2 text-sm text-muted-foreground">
        首次抓取会弹出浏览器，请扫码登录抖音
      </p>

      {/* 进度展示区：按任务状态展示不同文案与图标 */}
      {crawlError && (
        <div className="mt-3 flex items-center gap-2 text-sm text-destructive">
          <CircleAlert className="h-4 w-4 shrink-0" />
          <span>{crawlError}</span>
        </div>
      )}
      {task?.status === "running" && (
        <div className="mt-3 flex items-center gap-2 text-sm text-primary">
          <LoaderCircle className="h-4 w-4 animate-spin" />
          <span>
            抓取中… 已抓取{" "}
            <span className="tabular-nums">{task.crawled_count}</span> 个视频
          </span>
        </div>
      )}
      {task?.status === "done" && (
        <div className="mt-3 flex items-center gap-2 text-sm text-foreground">
          <Check className="h-4 w-4 shrink-0 text-primary" />
          <span>
            抓取完成，共{" "}
            <span className="tabular-nums">{task.crawled_count}</span> 个视频
          </span>
        </div>
      )}
      {task?.status === "failed" && (
        <div className="mt-3 flex items-center gap-2 text-sm text-destructive">
          <CircleAlert className="h-4 w-4 shrink-0" />
          <span>抓取失败：{task.error ?? "未知错误"}</span>
        </div>
      )}
      {task?.status === "interrupted" && (
        <div className="mt-3 flex items-center gap-2 text-sm text-muted-foreground">
          <TriangleAlert className="h-4 w-4 shrink-0" />
          <span>任务因服务重启中断</span>
        </div>
      )}
    </div>
  )
}

/**
 * 博主列表页：网格 + 分页。
 */
export function Creators() {
  const [page, setPage] = useState(1)

  const query = useQuery({
    queryKey: ["creators", page],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<Creator>>("/creators", {
        params: { page, page_size: PAGE_SIZE },
      })
      return res.data
    },
    staleTime: QUERY_STALE_TIME.creators,
  })

  const data = query.data
  const items = data?.items ?? []
  const total = data?.total ?? 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const hasPrev = page > 1
  const hasNext = page < totalPages
  // 数据量超过单页才需要分页 UI
  const showPagination = total > PAGE_SIZE

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="flex items-baseline justify-between">
        <h1 className="text-xl font-semibold tracking-tight">博主</h1>
        {total > 0 && (
          <span className="text-xs text-muted-foreground">
            共 {total} 位
          </span>
        )}
      </div>

      {/* 添加博主抓取入口：表单 + 进度展示 */}
      <AddCreatorBar />

      {/* 网格：auto-fill + minmax(280px, 1fr) */}
      <section className="mt-4">
        {query.isLoading ? (
          <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(280px,1fr))]">
            {Array.from({ length: 8 }).map((_, i) => (
              <CreatorSkeleton key={i} />
            ))}
          </div>
        ) : query.isError ? (
          <p className="py-6 text-center text-sm text-destructive">
            博主列表加载失败：{errMsg(query.error)}
          </p>
        ) : items.length === 0 ? (
          <p className="py-12 text-center text-sm text-muted-foreground">
            暂无博主数据
          </p>
        ) : (
          <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(280px,1fr))]">
            {items.map((c) => (
              <CreatorCard key={c.creator_hash} creator={c} />
            ))}
          </div>
        )}
      </section>

      {/* 分页：仅当总数超过单页时显示 */}
      {showPagination && (
        <div className="mt-6 flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            第 {page} / {totalPages} 页
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={!hasPrev || query.isFetching}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="size-4" />
              上一页
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!hasNext || query.isFetching}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              下一页
              <ChevronRight className="size-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}

export default Creators
