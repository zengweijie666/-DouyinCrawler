/**
 * 文件名: src/components/VideoCard.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 共享视频卡片组件。
 *   - 16:9 封面（cover_url 防盗链加载失败时回退为深灰占位 + 播放图标）
 *   - 标题（2 行截断）+ 博主昵称 + 点赞数 + 发布日期
 *   - has_script 时展示「已转写」徽标
 *   - 右上角星形收藏按钮：自包含 useMutation 调 POST/DELETE /api/favorites/{aweme_id}
 *     乐观更新本地状态；失败自动回滚；成功后调用可选 onToggleFavorite 通知父组件
 *   - hover：复用 index.css 的 .card-hover（translateY -2px + 阴影）
 *   - 点击/回车/空格跳转 /videos/{aweme_id}
 *   - 收藏按钮阻止冒泡，避免触发卡片跳转
 */
import { useEffect, useState, type KeyboardEvent, type MouseEvent } from "react"
import { useNavigate } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { Heart, Play, Star } from "lucide-react"
import { apiClient } from "@/lib/api"
import { Badge } from "@/components/ui/badge"
import { cn, formatCount } from "@/lib/utils"
import type { VideoBrief } from "@/lib/types"

export interface VideoCardProps {
  /** 视频摘要数据 */
  video: VideoBrief
  /**
   * 收藏切换成功后的回调（可选）。
   * @param id - 视频 aweme_id
   * @param current - 切换后的收藏状态（true=已收藏）
   */
  onToggleFavorite?: (id: string, current: boolean) => void
}

/**
 * 视频卡片：封面 + 元信息 + 收藏按钮 + 跳转详情。
 * @param props - video 必填，onToggleFavorite 可选
 */
export function VideoCard({ video, onToggleFavorite }: VideoCardProps) {
  const navigate = useNavigate()
  const [imgError, setImgError] = useState(false)
  const [isFav, setIsFav] = useState(video.is_favorite)

  // 父组件刷新传入新 is_favorite 时同步本地状态
  useEffect(() => {
    setIsFav(video.is_favorite)
  }, [video.is_favorite])

  /** 收藏切换 mutation：根据当前状态决定 POST（新增）或 DELETE（取消） */
  const favMutation = useMutation({
    mutationFn: async (currentlyFavorite: boolean) => {
      if (currentlyFavorite) {
        await apiClient.delete(`/favorites/${video.aweme_id}`)
      } else {
        await apiClient.post(`/favorites/${video.aweme_id}`)
      }
    },
    onMutate: (currentlyFavorite: boolean) => {
      const prev = currentlyFavorite
      // 乐观更新：立即翻转 UI
      setIsFav(!currentlyFavorite)
      return { prev }
    },
    onError: (_err, _vars, ctx) => {
      // 失败回滚
      if (ctx) setIsFav(ctx.prev)
    },
    onSuccess: (_data, currentlyFavorite: boolean) => {
      // current 参数含义：切换后的新状态
      onToggleFavorite?.(video.aweme_id, !currentlyFavorite)
    },
  })

  /** 卡片点击：跳转视频详情 */
  const handleCardClick = () => {
    navigate(`/videos/${video.aweme_id}`)
  }

  /** 卡片键盘交互：Enter / Space 触发跳转 */
  const handleCardKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault()
      navigate(`/videos/${video.aweme_id}`)
    }
  }

  /** 收藏按钮点击：阻止冒泡 + 触发 mutation */
  const handleFavClick = (e: MouseEvent) => {
    e.stopPropagation()
    e.preventDefault()
    if (favMutation.isPending) return
    favMutation.mutate(isFav)
  }

  /** 收藏按钮键盘交互：阻止冒泡 + 触发 mutation */
  const handleFavKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    e.stopPropagation()
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault()
      if (!favMutation.isPending) favMutation.mutate(isFav)
    }
  }

  /** 发布日期：用 toLocaleDateString 显示 create_time */
  const dateStr = video.create_time
    ? new Date(
        video.create_time > 1e12 ? video.create_time : video.create_time * 1000,
      ).toLocaleDateString()
    : "-"

  return (
    <div
      role="link"
      tabIndex={0}
      onClick={handleCardClick}
      onKeyDown={handleCardKeyDown}
      className="card-hover group block cursor-pointer overflow-hidden rounded-lg border bg-card"
      aria-label={`查看视频：${video.title || "无标题"}`}
    >
      {/* 封面 16:9 */}
      <div className="relative aspect-video bg-muted">
        {!imgError && video.cover_url ? (
          <img
            src={video.cover_url}
            alt={video.title || "视频封面"}
            loading="lazy"
            onError={() => setImgError(true)}
            className="size-full object-cover"
          />
        ) : (
          <div className="flex size-full items-center justify-center bg-foreground/5">
            <Play className="size-8 text-foreground/30" aria-hidden="true" />
          </div>
        )}
        {/* 收藏按钮：右上角，纯色背景避免玻璃态 */}
        <button
          type="button"
          onClick={handleFavClick}
          onKeyDown={handleFavKeyDown}
          aria-pressed={isFav}
          aria-label={isFav ? "取消收藏" : "收藏视频"}
          disabled={favMutation.isPending}
          className="absolute right-2 top-2 inline-flex size-8 items-center justify-center rounded-full bg-background text-foreground shadow-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
        >
          <Star
            className={cn(
              "size-4 transition-colors",
              isFav ? "fill-primary text-primary" : "text-foreground/60",
            )}
            aria-hidden="true"
          />
        </button>
      </div>
      {/* 文本信息区 */}
      <div className="space-y-2 p-3">
        <h3 className="line-clamp-2 min-h-[2.6rem] text-sm font-medium leading-snug">
          {video.title || "无标题"}
        </h3>
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span className="truncate">{video.nickname || "未知博主"}</span>
          <span className="flex shrink-0 items-center gap-1">
            <Heart className="size-3" aria-hidden="true" />
            {formatCount(video.liked_count)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">{dateStr}</span>
          {video.has_script && (
            <Badge variant="secondary" className="text-[10px]">
              已转写
            </Badge>
          )}
        </div>
      </div>
    </div>
  )
}

export default VideoCard
