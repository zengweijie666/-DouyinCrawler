/**
 * 文件名: src/pages/CreatorDetail.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 博主详情页。
 *   - 路由参数 :id 实为 creator_hash
 *   - 调 GET /api/creators/{hash} 与 GET /api/creators/{hash}/videos
 *   - 顶部：大头像 + 昵称 + 签名 + 视频数 + 总点赞 + 首次/最近抓取时间
 *   - 下方：视频网格（复用 VideoCard）
 *   - 分页：上一页/下一页（total > page_size 时显示）
 *   - id 变化时重置页码；加载/错误/空态均不崩溃
 */
import { useEffect, useState } from "react"
import { Link, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { apiClient } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { VideoCard } from "@/components/VideoCard"
import { formatCount, formatTimestamp } from "@/lib/utils"
import type { Creator, PaginatedResponse, VideoBrief } from "@/lib/types"

/** 单页大小：固定 20 */
const PAGE_SIZE = 20

/** 把 TanStack Query 的 unknown error 转为可读字符串 */
function errMsg(err: unknown): string {
  if (err instanceof Error) return err.message
  if (typeof err === "string") return err
  return "未知错误"
}

/** 视频网格骨架 */
function VideoGridSkeleton() {
  return (
    <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]">
      {Array.from({ length: 8 }).map((_, i) => (
        <div
          key={i}
          className="overflow-hidden rounded-lg border bg-card"
        >
          <div className="aspect-video animate-pulse bg-muted" />
          <div className="space-y-2 p-3">
            <div className="h-4 w-full animate-pulse rounded bg-muted" />
            <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
          </div>
        </div>
      ))}
    </div>
  )
}

/** 博主详情头部：头像 + 信息 */
function CreatorHeader({ creator }: { creator: Creator }) {
  const [avatarError, setAvatarError] = useState(false)
  const initial = (creator.nickname?.[0] ?? "?").toUpperCase()

  return (
    <section className="flex flex-col gap-4 sm:flex-row sm:items-start">
      {/* 大头像 96px */}
      <div className="size-24 shrink-0 overflow-hidden rounded-full bg-muted">
        {!avatarError && creator.avatar_url ? (
          <img
            src={creator.avatar_url}
            alt={creator.nickname || "博主头像"}
            onError={() => setAvatarError(true)}
            className="size-full object-cover"
          />
        ) : (
          <div className="flex size-full items-center justify-center bg-accent text-2xl font-medium text-accent-foreground">
            {initial}
          </div>
        )}
      </div>
      {/* 信息 */}
      <div className="min-w-0 flex-1">
        <h1 className="text-xl font-semibold tracking-tight">
          {creator.nickname || "未知博主"}
        </h1>
        {creator.signature && (
          <p className="mt-1 line-clamp-3 text-sm text-muted-foreground">
            {creator.signature}
          </p>
        )}
        {/* 统计行 */}
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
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
          <span>
            首次抓取：
            <span className="tabular-nums text-foreground">
              {formatTimestamp(creator.first_crawl_ts)}
            </span>
          </span>
          <span>
            最近抓取：
            <span className="tabular-nums text-foreground">
              {formatTimestamp(creator.last_crawl_ts)}
            </span>
          </span>
        </div>
      </div>
    </section>
  )
}

/**
 * 博主详情页：博主信息 + 视频列表 + 分页。
 */
export function CreatorDetail() {
  const { id } = useParams<{ id: string }>()
  const [page, setPage] = useState(1)

  // 切换博主时重置页码
  useEffect(() => {
    setPage(1)
  }, [id])

  const creatorQuery = useQuery({
    queryKey: ["creator", id],
    enabled: !!id,
    queryFn: async () => {
      const res = await apiClient.get<Creator>(`/creators/${id}`)
      return res.data
    },
  })

  const videosQuery = useQuery({
    queryKey: ["creator", id, "videos", page],
    enabled: !!id,
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<VideoBrief>>(
        `/creators/${id}/videos`,
        { params: { page, page_size: PAGE_SIZE } },
      )
      return res.data
    },
  })

  if (!id) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-10 text-sm text-muted-foreground">
        未提供博主 ID。
      </div>
    )
  }

  const videos = videosQuery.data?.items ?? []
  const total = videosQuery.data?.total ?? 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const hasPrev = page > 1
  const hasNext = page < totalPages
  const showPagination = total > PAGE_SIZE

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      {/* 返回链接 */}
      <Link
        to="/creators"
        className="mb-4 inline-flex items-center gap-1 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        <ChevronLeft className="size-3" />
        返回博主列表
      </Link>

      {/* 顶部博主信息 */}
      {creatorQuery.isLoading ? (
        <section className="flex items-start gap-4">
          <div className="size-24 shrink-0 animate-pulse rounded-full bg-muted" />
          <div className="flex-1 space-y-2 pt-2">
            <div className="h-6 w-1/3 animate-pulse rounded bg-muted" />
            <div className="h-4 w-2/3 animate-pulse rounded bg-muted" />
            <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
          </div>
        </section>
      ) : creatorQuery.isError ? (
        <section className="rounded-lg border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
          博主信息加载失败：{errMsg(creatorQuery.error)}
        </section>
      ) : creatorQuery.data ? (
        <CreatorHeader creator={creatorQuery.data} />
      ) : null}

      {/* 视频列表 */}
      <section className="mt-8" aria-label="该博主的视频">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="text-sm font-semibold tracking-tight">视频</h2>
          {total > 0 && (
            <span className="text-xs text-muted-foreground">共 {total} 个</span>
          )}
        </div>
        {videosQuery.isLoading ? (
          <VideoGridSkeleton />
        ) : videosQuery.isError ? (
          <p className="py-6 text-center text-sm text-destructive">
            视频列表加载失败：{errMsg(videosQuery.error)}
          </p>
        ) : videos.length === 0 ? (
          <p className="py-12 text-center text-sm text-muted-foreground">
            该博主暂无视频
          </p>
        ) : (
          <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]">
            {videos.map((v) => (
              <VideoCard key={v.aweme_id} video={v} />
            ))}
          </div>
        )}

        {/* 分页 */}
        {showPagination && (
          <div className="mt-6 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">
              第 {page} / {totalPages} 页
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={!hasPrev || videosQuery.isFetching}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="size-4" />
                上一页
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={!hasNext || videosQuery.isFetching}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                下一页
                <ChevronRight className="size-4" />
              </Button>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

export default CreatorDetail
