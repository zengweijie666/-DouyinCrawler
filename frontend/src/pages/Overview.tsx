/**
 * 文件名: src/pages/Overview.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 概览页。
 *   - 调 GET /api/stats 与 GET /api/stats/recent-videos?limit=10
 *   - 统计区：横向紧凑数据条（5 个小区块 + 分隔线 + surface 背景，非 hero-metric）
 *     · 博主数 / 视频数 / 口播稿总字数 / 近7天抓取数 / 总视频时长（后端为 0 显示 "-"）
 *   - 最近视频区：横向滚动卡片列表（复用 VideoCard）
 *   - 加载/错误/空态均不崩溃
 */
import { useQuery } from "@tanstack/react-query"
import { apiClient, QUERY_STALE_TIME } from "@/lib/api"
import { VideoCard } from "@/components/VideoCard"
import { formatCount, formatDuration } from "@/lib/utils"
import type { Stats, VideoBrief } from "@/lib/types"

/** 把 TanStack Query 的 unknown error 转为可读字符串 */
function errMsg(err: unknown): string {
  if (err instanceof Error) return err.message
  if (typeof err === "string") return err
  return "未知错误"
}

/** 统计小区块：标签 + 数值；加载中显示骨架 */
function StatCell({
  label,
  value,
  loading,
}: {
  label: string
  value: string
  loading: boolean
}) {
  return (
    <div className="flex flex-col gap-1 bg-surface px-4 py-3">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="text-base font-semibold tabular-nums text-foreground">
        {loading ? (
          <span className="inline-block h-4 w-12 animate-pulse rounded bg-muted" />
        ) : (
          value
        )}
      </span>
    </div>
  )
}

/** 最近视频骨架卡片 */
function RecentSkeleton() {
  return (
    <div className="w-64 shrink-0 overflow-hidden rounded-lg border bg-card">
      <div className="aspect-video animate-pulse bg-muted" />
      <div className="space-y-2 p-3">
        <div className="h-4 w-full animate-pulse rounded bg-muted" />
        <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
      </div>
    </div>
  )
}

/**
 * 概览页：统计条 + 最近视频横向滚动。
 */
export function Overview() {
  const statsQuery = useQuery({
    queryKey: ["stats"],
    queryFn: async () => {
      const res = await apiClient.get<Stats>("/stats")
      return res.data
    },
    staleTime: QUERY_STALE_TIME.stats,
  })

  const recentQuery = useQuery({
    queryKey: ["stats", "recent-videos"],
    queryFn: async () => {
      const res = await apiClient.get<VideoBrief[]>("/stats/recent-videos", {
        params: { limit: 10 },
      })
      return res.data
    },
  })

  const stats = statsQuery.data
  const recent = recentQuery.data ?? []
  const statsLoading = statsQuery.isLoading

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <h1 className="text-xl font-semibold tracking-tight">概览</h1>

      {/* 统计条：5 个小区块，分隔线由 gap-px + bg-border 形成 */}
      <section className="mt-4" aria-label="数据统计">
        <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-3 lg:grid-cols-5">
          <StatCell
            label="博主"
            value={stats ? String(stats.creator_count) : "-"}
            loading={statsLoading}
          />
          <StatCell
            label="视频"
            value={stats ? String(stats.video_count) : "-"}
            loading={statsLoading}
          />
          <StatCell
            label="口播稿字数"
            value={stats ? formatCount(stats.total_script_chars) : "-"}
            loading={statsLoading}
          />
          <StatCell
            label="近7天抓取"
            value={stats ? String(stats.recent_7d_count) : "-"}
            loading={statsLoading}
          />
          <StatCell
            label="总视频时长"
            value={
              stats ? formatDuration(stats.total_video_seconds) : "-"
            }
            loading={statsLoading}
          />
        </div>
        {statsQuery.isError && (
          <p className="mt-2 text-xs text-destructive">
            统计加载失败：{errMsg(statsQuery.error)}
          </p>
        )}
      </section>

      {/* 最近视频：横向滚动 */}
      <section className="mt-8" aria-label="最近视频">
        <h2 className="mb-3 text-sm font-semibold tracking-tight">最近视频</h2>
        {recentQuery.isLoading ? (
          <div className="flex gap-4 overflow-x-auto pb-2">
            {Array.from({ length: 6 }).map((_, i) => (
              <RecentSkeleton key={i} />
            ))}
          </div>
        ) : recentQuery.isError ? (
          <p className="text-sm text-destructive">
            最近视频加载失败：{errMsg(recentQuery.error)}
          </p>
        ) : recent.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">
            暂无最近视频
          </p>
        ) : (
          <div className="flex gap-4 overflow-x-auto pb-2">
            {recent.map((v) => (
              <div key={v.aweme_id} className="w-64 shrink-0">
                <VideoCard video={v} />
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default Overview
