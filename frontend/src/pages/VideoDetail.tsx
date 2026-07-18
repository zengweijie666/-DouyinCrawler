/**
 * 文件名: src/pages/VideoDetail.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 视频详情页（路由 /videos/:id）。
 *   - 两栏布局：中（HTML5 播放器 + 元信息 + 分类） / 右（口播稿阅读区）
 *     左侧导航由 AppShell 提供，故页面内不再重复侧栏。
 *   - TanStack Query：
 *       · 详情查询 useQuery(/api/videos/{id})
 *       · 视频已选分类 useQuery(/api/videos/{id}/categories) —— 带颜色
 *       · 全部分类 useQuery(/api/categories) —— 编辑弹窗用
 *       · 收藏切换 useMutation（乐观更新，即时反馈）
 *       · 分类更新 useMutation（成功后 invalidate 详情与已选分类）
 *   - 设计约束：播放器深色背景、其余浅色；元信息用分隔线而非卡片；
 *     口播稿阅读区行高 1.6、行宽 cap 72ch、正文对比度 ≥4.5:1；
 *     收藏按钮即时反馈；动画遵 prefers-reduced-motion（全局已降级）。
 */
import { useEffect, useState, type ComponentType } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  Bookmark,
  Check,
  Clock,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Film,
  Heart,
  MessageCircle,
  Pencil,
  Share2,
  Star,
  X,
} from "lucide-react"
import { apiClient, QUERY_STALE_TIME } from "@/lib/api"
import type { Category, VideoDetail as VideoDetailType } from "@/lib/types"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { cn } from "@/lib/utils"

/** 详情查询 key 工厂 */
const detailKey = (id: string) => ["video", id] as const
/** 视频已选分类查询 key 工厂 */
const videoCatsKey = (id: string) => ["video", id, "categories"] as const
/** 全部分类查询 key */
const allCatsKey = () => ["categories"] as const

/** 图标类型：接受 className 的组件（lucide 图标均兼容） */
type IconType = ComponentType<{ className?: string }>

/**
 * 秒级 unix 时间戳格式化为 YYYY-MM-DD。
 * @param ts - 秒级时间戳
 * @returns 本地日期字符串，0 值返回 “—”
 */
function formatDate(ts: number): string {
  if (!ts) return "—"
  const d = new Date(ts * 1000)
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, "0")
  const day = String(d.getDate()).padStart(2, "0")
  return `${y}-${m}-${day}`
}

/**
 * 计数字符串格式化为带千分位的可读串。
 * @param s - 后端返回的字符串计数
 * @returns 非数字原样返回，数字按 zh-CN 千分位
 */
function formatCount(s: string): string {
  const n = Number(s)
  if (!Number.isFinite(n)) return s
  return n.toLocaleString("zh-CN")
}

/**
 * 元信息统计单项：图标 + 值，label 仅供无障碍读屏。
 * @param props.icon - 图标组件
 * @param props.value - 显示值
 * @param props.label - sr-only 标签
 */
function StatItem({
  icon: Icon,
  value,
  label,
}: {
  icon: IconType
  value: string
  label: string
}) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
      <Icon className="size-3.5" aria-hidden="true" />
      <span className="font-medium text-foreground">{value}</span>
      <span className="sr-only">{label}</span>
    </span>
  )
}

/**
 * 复制按钮：写入剪贴板并给出“已复制”即时反馈。
 * @param props.text - 待复制文本
 * @param props.label - 默认按钮文案
 */
function CopyButton({
  text,
  label = "复制全文",
}: {
  text: string
  label?: string
}) {
  const [copied, setCopied] = useState(false)

  /** 点击复制：尝试剪贴板 API，成功后 1.5s 内显示“已复制” */
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      // 剪贴板不可用时静默失败，避免打断阅读
    }
  }

  return (
    <Button variant="outline" size="sm" onClick={handleCopy}>
      {copied ? (
        <Check className="size-4" />
      ) : (
        <Copy className="size-4" />
      )}
      {copied ? "已复制" : label}
    </Button>
  )
}

/**
 * 分类编辑弹窗：勾选全部分类，保存时回调提交选中的 id 列表。
 * @param props.open - 是否显示
 * @param props.allCategories - 全部分类（带颜色与计数）
 * @param props.initialSelected - 打开时的已选 id 列表
 * @param props.onClose - 关闭回调
 * @param props.onSubmit - 保存回调，入参为选中的 id 数组
 * @param props.submitting - 是否提交中（禁用按钮）
 */
function CategoryEditDialog({
  open,
  allCategories,
  initialSelected,
  onClose,
  onSubmit,
  submitting,
}: {
  open: boolean
  allCategories: Category[]
  initialSelected: number[]
  onClose: () => void
  onSubmit: (ids: number[]) => void
  submitting: boolean
}) {
  const [selected, setSelected] = useState<Set<number>>(
    () => new Set(initialSelected),
  )

  // 弹窗每次打开时重置为最新已选状态
  useEffect(() => {
    if (open) setSelected(new Set(initialSelected))
  }, [open, initialSelected])

  if (!open) return null

  /** 切换某分类的选中态 */
  const toggle = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* 遮罩：点击关闭 */}
      <div
        className="absolute inset-0 bg-foreground/30"
        onClick={onClose}
        aria-hidden="true"
      />
      {/* 面板 */}
      <div
        role="dialog"
        aria-modal="true"
        aria-label="编辑分类"
        className="relative z-10 w-full max-w-md rounded-lg border bg-card p-5 shadow-lg"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold tracking-tight">编辑分类</h2>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            aria-label="关闭"
          >
            <X className="size-4" />
          </Button>
        </div>
        <Separator className="my-4" />
        {allCategories.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            暂无分类，请先到“分类管理”创建。
          </p>
        ) : (
          <ScrollArea className="max-h-72">
            <ul className="space-y-0.5">
              {allCategories.map((cat) => {
                const checked = selected.has(cat.id)
                return (
                  <li key={cat.id}>
                    <label className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-1.5 text-sm hover:bg-accent">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggle(cat.id)}
                        className="size-4 rounded border-input accent-[var(--primary)]"
                      />
                      <span
                        className="size-2.5 rounded-full"
                        style={{ backgroundColor: cat.color }}
                        aria-hidden="true"
                      />
                      <span className="flex-1 text-foreground">{cat.name}</span>
                      <span className="text-xs text-muted-foreground">
                        {cat.video_count}
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
          </ScrollArea>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            取消
          </Button>
          <Button
            disabled={submitting || allCategories.length === 0}
            onClick={() => onSubmit(Array.from(selected))}
          >
            {submitting ? "保存中…" : "保存"}
          </Button>
        </div>
      </div>
    </div>
  )
}

/**
 * 视频详情页。读取 :id 路由参数，两栏布局展示播放器/元信息/口播稿。
 */
export function VideoDetail() {
  const { id = "" } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [editOpen, setEditOpen] = useState(false)

  // 详情查询
  const detailQuery = useQuery({
    queryKey: detailKey(id),
    queryFn: async () => {
      const res = await apiClient.get<VideoDetailType>(`/videos/${id}`)
      return res.data
    },
    enabled: !!id,
    staleTime: QUERY_STALE_TIME.videoDetail,
  })

  // 视频已选分类（带颜色，用于展示）
  const videoCatsQuery = useQuery({
    queryKey: videoCatsKey(id),
    queryFn: async () => {
      const res = await apiClient.get<Category[]>(`/videos/${id}/categories`)
      return res.data
    },
    enabled: !!id,
  })

  // 全部分类（编辑弹窗用）
  const allCatsQuery = useQuery({
    queryKey: allCatsKey(),
    queryFn: async () => {
      const res = await apiClient.get<Category[]>("/categories")
      return res.data
    },
  })

  // 收藏切换：乐观更新，按钮即时反馈
  const favMutation = useMutation({
    mutationFn: async (next: boolean) => {
      if (next) {
        await apiClient.post(`/favorites/${id}`)
      } else {
        await apiClient.delete(`/favorites/${id}`)
      }
    },
    onMutate: async (next) => {
      await qc.cancelQueries({ queryKey: detailKey(id) })
      const prev = qc.getQueryData<VideoDetailType>(detailKey(id))
      if (prev) {
        qc.setQueryData<VideoDetailType>(detailKey(id), {
          ...prev,
          is_favorite: next,
        })
      }
      return { prev }
    },
    onError: (_err, _next, ctx) => {
      if (ctx?.prev) qc.setQueryData(detailKey(id), ctx.prev)
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: detailKey(id) })
    },
  })

  // 分类更新：成功后失效详情与已选分类查询
  const catMutation = useMutation({
    mutationFn: async (categoryIds: number[]) => {
      await apiClient.post(`/videos/${id}/categories`, {
        category_ids: categoryIds,
      })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: detailKey(id) })
      qc.invalidateQueries({ queryKey: videoCatsKey(id) })
    },
  })

  /** 返回上一页；无历史则回视频库 */
  const handleBack = () => {
    if (window.history.length > 1) navigate(-1)
    else navigate("/videos")
  }

  /** 提交分类选择 */
  const handleSaveCats = (ids: number[]) => {
    catMutation.mutate(ids, {
      onSuccess: () => setEditOpen(false),
    })
  }

  // 加载态
  if (detailQuery.isLoading) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
        加载中…
      </div>
    )
  }

  // 错误态
  if (detailQuery.isError || !detailQuery.data) {
    return (
      <div className="mx-auto flex max-w-md flex-col items-center gap-3 px-6 py-16 text-center">
        <Film className="size-8 text-muted-foreground" />
        <p className="text-sm text-muted-foreground">
          {detailQuery.error instanceof Error
            ? detailQuery.error.message
            : "视频加载失败"}
        </p>
        <Button variant="outline" size="sm" onClick={() => detailQuery.refetch()}>
          重试
        </Button>
      </div>
    )
  }

  const detail = detailQuery.data
  const videoCats = videoCatsQuery.data ?? []
  const script = detail.script_content

  return (
    <div className="flex flex-col lg:h-full lg:flex-row">
      {/* 中栏：播放器 + 元信息 + 分类 */}
      <main className="flex-1 lg:h-full lg:overflow-auto">
        <div className="mx-auto max-w-3xl px-5 py-6 lg:px-8">
          {/* 返回 */}
          <Button
            variant="ghost"
            size="sm"
            onClick={handleBack}
            className="-ml-2 mb-4"
          >
            <ArrowLeft className="size-4" />
            返回
          </Button>

          {/* 播放器：16:9 深色容器 */}
          <div
            className="relative w-full overflow-hidden rounded-lg bg-black"
            style={{ aspectRatio: "16 / 9" }}
          >
            {detail.has_video ? (
              <video
                src={`/media/${id}/video.mp4`}
                controls
                preload="metadata"
                className="absolute inset-0 size-full"
              >
                您的浏览器不支持视频播放。
              </video>
            ) : (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-neutral-400">
                <Film className="size-10" aria-hidden="true" />
                <span className="text-sm">视频未下载</span>
              </div>
            )}
          </div>

          {/* 标题 */}
          <h1 className="mt-5 text-xl font-semibold tracking-tight">
            {detail.title || "无标题"}
          </h1>

          {/* 元信息：博主 + 发布时间 + 点赞 + 收藏 + 评论 + 分享，分隔线分隔 */}
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
            <Link
              to={`/creators/${detail.creator_hash}`}
              className="text-sm font-medium text-foreground hover:text-primary hover:underline"
            >
              @{detail.nickname}
            </Link>
            <Separator orientation="vertical" className="h-4" />
            <StatItem
              icon={Clock}
              value={formatDate(detail.create_time)}
              label="发布时间"
            />
            <Separator orientation="vertical" className="h-4" />
            <StatItem
              icon={Heart}
              value={formatCount(detail.liked_count)}
              label="点赞"
            />
            <Separator orientation="vertical" className="h-4" />
            <StatItem
              icon={Bookmark}
              value={formatCount(detail.collected_count)}
              label="收藏"
            />
            <Separator orientation="vertical" className="h-4" />
            <StatItem
              icon={MessageCircle}
              value={formatCount(detail.comment_count)}
              label="评论"
            />
            <Separator orientation="vertical" className="h-4" />
            <StatItem
              icon={Share2}
              value={formatCount(detail.share_count)}
              label="分享"
            />
          </div>

          {/* 描述 */}
          {detail.desc && (
            <p className="mt-3 whitespace-pre-wrap text-sm text-muted-foreground">
              {detail.desc}
            </p>
          )}

          {/* 原文链接 */}
          {detail.aweme_url && (
            <a
              href={detail.aweme_url}
              target="_blank"
              rel="noreferrer"
              className="mt-2 inline-flex items-center gap-1 text-xs text-primary hover:underline"
            >
              <ExternalLink className="size-3" />
              原文链接
            </a>
          )}

          {/* 操作按钮 */}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Button
              variant={detail.is_favorite ? "default" : "outline"}
              size="sm"
              onClick={() => favMutation.mutate(!detail.is_favorite)}
              disabled={favMutation.isPending}
              aria-pressed={detail.is_favorite}
            >
              <Star
                className={cn("size-4", detail.is_favorite && "fill-current")}
              />
              {detail.is_favorite ? "已收藏" : "收藏"}
            </Button>
            {script && (
              <>
                <Button asChild variant="outline" size="sm">
                  <a href={`/api/export/script/${id}`} download>
                    <Download className="size-4" />
                    导出口播稿
                  </a>
                </Button>
                <CopyButton text={script} label="复制口播稿" />
              </>
            )}
          </div>

          {/* 分类 */}
          <div className="mt-6">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold tracking-tight">分类</h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setEditOpen(true)}
              >
                <Pencil className="size-4" />
                编辑分类
              </Button>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {videoCatsQuery.isLoading ? (
                <span className="text-sm text-muted-foreground">加载中…</span>
              ) : videoCats.length === 0 ? (
                <span className="text-sm text-muted-foreground">未分类</span>
              ) : (
                videoCats.map((c) => (
                  <Badge
                    key={c.id}
                    style={{
                      backgroundColor: c.color,
                      color: "#ffffff",
                      borderColor: c.color,
                    }}
                  >
                    {c.name}
                  </Badge>
                ))
              )}
            </div>
          </div>
        </div>
      </main>

      {/* 右栏：口播稿阅读区 */}
      <aside className="flex w-full flex-col border-t bg-surface lg:h-full lg:w-[400px] lg:border-l lg:border-t-0 lg:overflow-hidden">
        <div className="flex h-12 shrink-0 items-center justify-between border-b px-5">
          <div className="flex items-center gap-2">
            <FileText className="size-4 text-muted-foreground" />
            <h2 className="text-sm font-semibold tracking-tight">口播稿</h2>
            {script && (
              <span className="text-xs text-muted-foreground">
                {script.length} 字
              </span>
            )}
          </div>
          {script && <CopyButton text={script} />}
        </div>
        {script ? (
          <ScrollArea className="flex-1">
            <div className="px-5 py-4">
              <p
                className="whitespace-pre-wrap text-[15px] leading-[1.6] text-foreground"
                style={{ maxWidth: "72ch" }}
              >
                {script}
              </p>
            </div>
          </ScrollArea>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-2 text-muted-foreground">
            <FileText className="size-8" aria-hidden="true" />
            <span className="text-sm">暂无口播稿</span>
          </div>
        )}
      </aside>

      {/* 分类编辑弹窗 */}
      <CategoryEditDialog
        open={editOpen}
        allCategories={allCatsQuery.data ?? []}
        initialSelected={videoCats.map((c) => c.id)}
        onClose={() => setEditOpen(false)}
        onSubmit={handleSaveCats}
        submitting={catMutation.isPending}
      />
    </div>
  )
}

export default VideoDetail
