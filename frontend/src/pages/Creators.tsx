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
 */
import { useState, type KeyboardEvent } from "react"
import { useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { apiClient } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { formatCount } from "@/lib/utils"
import type { Creator, PaginatedResponse } from "@/lib/types"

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
