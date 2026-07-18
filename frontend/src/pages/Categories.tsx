/**
 * 文件名: src/pages/Categories.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 分类管理页（替换占位）。
 *   - 分类列表 CRUD：GET/POST/PUT/DELETE /api/categories
 *   - 关键词规则配置：keywords 字段（逗号分隔），列表中以 Badge 展示
 *   - 一键自动归类：
 *       1) POST /api/categories/{id}/auto-classify?confirm=false 获取建议列表
 *       2) 用户勾选后批量 POST /api/videos/{aweme_id}/categories 落库
 *   - TanStack Query：useQuery 查询列表，useMutation 增删改 + invalidate
 *   - 设计约束：分隔线分行（divide-y，非卡片网格）、12px 颜色圆点、
 *     聚焦环用 var(--ring)、prefers-reduced-motion 全局已降级
 */
import { useMemo, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Pencil, Plus, Sparkles, Trash2, X } from "lucide-react"
import { apiClient, QUERY_STALE_TIME } from "@/lib/api"
import type { AutoClassifySuggestion, Category } from "@/lib/types"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"

/** 分类 Query Key（用于 invalidate） */
const CATEGORIES_KEY = ["categories"] as const

/** 新建/编辑表单字段 */
interface CategoryFormData {
  name: string
  color: string
  sort_order: number
  keywords: string
}

/** 表单空值（新建模式初始态） */
const EMPTY_FORM: CategoryFormData = {
  name: "",
  color: "#6b7280",
  sort_order: 0,
  keywords: "",
}

/** 预设色板（克制，6 色 + 灰） */
const PRESET_COLORS = [
  "#6b7280", // 中性灰
  "#ef4444", // 红
  "#f59e0b", // 橙
  "#10b981", // 绿
  "#3b82f6", // 蓝
  "#8b5cf6", // 紫
]

/**
 * 获取分类列表（按 sort_order 升序）。
 * @returns Promise<Category[]>
 */
async function fetchCategories(): Promise<Category[]> {
  const res = await apiClient.get<Category[]>("/categories")
  return res.data
}

/**
 * 创建分类。
 * @param body - 表单数据
 * @returns Promise<Category>
 */
async function createCategory(body: CategoryFormData): Promise<Category> {
  const res = await apiClient.post<Category>("/categories", body)
  return res.data
}

/**
 * 更新分类。
 * @param params - id 与表单数据
 * @returns Promise<Category>
 */
async function updateCategory({
  id,
  body,
}: {
  id: number
  body: CategoryFormData
}): Promise<Category> {
  const res = await apiClient.put<Category>(`/categories/${id}`, body)
  return res.data
}

/**
 * 删除分类。
 * @param id - 分类 ID
 * @returns Promise<{ok: boolean}>
 */
async function deleteCategory(id: number): Promise<{ ok: boolean }> {
  const res = await apiClient.delete<{ ok: boolean }>(`/categories/${id}`)
  return res.data
}

/**
 * 调用自动归类建议（confirm=false，仅返回建议不落库）。
 * @param id - 分类 ID
 * @returns Promise<AutoClassifySuggestion[]>
 */
async function fetchAutoClassifySuggestions(
  id: number,
): Promise<AutoClassifySuggestion[]> {
  const res = await apiClient.post<AutoClassifySuggestion[]>(
    `/categories/${id}/auto-classify?confirm=false`,
  )
  return res.data
}

/**
 * 批量归类视频到指定分类。
 * 后端 POST /videos/{aweme_id}/categories 接收 category_ids 列表，
 * 此处对每个选中视频调用一次，将该分类追加进去。
 * @param params - awemeIds 与 categoryId
 * @returns Promise<{ok: boolean}>
 */
async function assignVideosToCategory({
  awemeIds,
  categoryId,
}: {
  awemeIds: string[]
  categoryId: number
}): Promise<{ ok: boolean }> {
  await Promise.all(
    awemeIds.map((aid) =>
      apiClient.post(`/videos/${aid}/categories`, {
        category_ids: [categoryId],
      }),
    ),
  )
  return { ok: true }
}

/**
 * 解析分类的 keywords 字符串为列表。
 * @param raw - 原始字符串（逗号分隔）
 * @returns 关键词数组（去空去重）
 */
function parseKeywords(raw?: string): string[] {
  const trimmed = raw?.trim()
  if (!trimmed) return []
  const seen = new Set<string>()
  const result: string[] = []
  for (const k of trimmed.split(",")) {
    const kw = k.trim()
    if (kw && !seen.has(kw)) {
      seen.add(kw)
      result.push(kw)
    }
  }
  return result
}

/* ------------------------------------------------------------------ */
/* 分类行                                                              */
/* ------------------------------------------------------------------ */

/** 分类行 Props */
interface CategoryRowProps {
  /** 当前分类 */
  category: Category
  /** 编辑回调 */
  onEdit: (cat: Category) => void
  /** 删除回调 */
  onDelete: (cat: Category) => void
  /** 自动归类回调 */
  onAutoClassify: (cat: Category) => void
  /** 是否正在删除此行 */
  isDeleting: boolean
}

/**
 * 单行分类展示。
 * @param props - 见 CategoryRowProps
 */
function CategoryRow({
  category,
  onEdit,
  onDelete,
  onAutoClassify,
  isDeleting,
}: CategoryRowProps) {
  const keywords = useMemo(
    () => parseKeywords(category.keywords),
    [category.keywords],
  )

  return (
    <li className="flex flex-wrap items-center gap-3 py-4">
      {/* 颜色圆点 12px（size-3 = 0.75rem = 12px） */}
      <span
        className="size-3 shrink-0 rounded-full"
        style={{ backgroundColor: category.color }}
        aria-hidden="true"
      />
      {/* 名称 + 视频数 + 关键词 */}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <span className="text-sm font-medium">{category.name}</span>
          <span className="text-xs text-muted-foreground">
            {category.video_count} 个视频
          </span>
          {category.sort_order !== 0 && (
            <span className="text-xs text-muted-foreground">
              · 序号 {category.sort_order}
            </span>
          )}
        </div>
        {keywords.length > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {keywords.map((kw) => (
              <Badge key={kw} variant="secondary" className="text-xs">
                {kw}
              </Badge>
            ))}
          </div>
        )}
      </div>
      {/* 操作 */}
      <div className="flex items-center gap-1">
        <Button
          variant="outline"
          size="sm"
          onClick={() => onAutoClassify(category)}
        >
          <Sparkles className="size-3.5" />
          自动归类
        </Button>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => onEdit(category)}
          aria-label={`编辑分类 ${category.name}`}
        >
          <Pencil className="size-4" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => onDelete(category)}
          disabled={isDeleting}
          aria-label={`删除分类 ${category.name}`}
        >
          <Trash2 className="size-4" />
        </Button>
      </div>
    </li>
  )
}

/* ------------------------------------------------------------------ */
/* 新建/编辑表单模态                                                   */
/* ------------------------------------------------------------------ */

/** 表单模态 Props */
interface CategoryFormModalProps {
  /** 初始分类（null = 新建模式） */
  initial: Category | null
  /** 关闭回调 */
  onClose: () => void
  /** 提交回调 */
  onSubmit: (data: CategoryFormData) => void
  /** 是否提交中 */
  isSubmitting: boolean
  /** 提交错误 */
  error?: Error | null
}

/**
 * 新建/编辑分类表单模态。
 * 仅在父组件挂载时渲染，故 useState 初始值可直接从 initial 计算。
 * @param props - 见 CategoryFormModalProps
 */
function CategoryFormModal({
  initial,
  onClose,
  onSubmit,
  isSubmitting,
  error,
}: CategoryFormModalProps) {
  const [form, setForm] = useState<CategoryFormData>(() =>
    initial
      ? {
          name: initial.name,
          color: initial.color,
          sort_order: initial.sort_order,
          keywords: initial.keywords ?? "",
        }
      : EMPTY_FORM,
  )

  /** 通用字段更新 */
  const setField = <K extends keyof CategoryFormData>(
    key: K,
    value: CategoryFormData[K],
  ) => setForm((prev) => ({ ...prev, [key]: value }))

  /** 表单提交 */
  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!form.name.trim()) return
    onSubmit(form)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="cat-form-title"
    >
      {/* 遮罩 */}
      <div
        className="absolute inset-0 bg-foreground/20"
        onClick={onClose}
        aria-hidden="true"
      />
      {/* 内容 */}
      <div className="relative z-10 w-full max-w-md rounded-lg border bg-card p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2
            id="cat-form-title"
            className="text-base font-semibold tracking-tight"
          >
            {initial ? "编辑分类" : "新建分类"}
          </h2>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            aria-label="关闭"
          >
            <X className="size-4" />
          </Button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* 名称 */}
          <div className="space-y-1.5">
            <label htmlFor="cat-name" className="text-sm font-medium">
              名称 <span className="text-destructive">*</span>
            </label>
            <Input
              id="cat-name"
              required
              value={form.name}
              onChange={(e) => setField("name", e.target.value)}
              placeholder="如：算法题解"
              autoFocus
            />
          </div>

          {/* 颜色 */}
          <div className="space-y-1.5">
            <label className="text-sm font-medium">颜色</label>
            <div className="flex items-center gap-3">
              <input
                type="color"
                value={form.color}
                onChange={(e) => setField("color", e.target.value)}
                className="h-9 w-12 cursor-pointer rounded-md border border-input bg-background p-1"
                aria-label="自定义颜色"
              />
              <div className="flex flex-wrap gap-1.5">
                {PRESET_COLORS.map((c) => {
                  const active =
                    form.color.toLowerCase() === c.toLowerCase()
                  return (
                    <button
                      key={c}
                      type="button"
                      onClick={() => setField("color", c)}
                      className={cn(
                        "size-6 rounded-full border transition-transform",
                        active
                          ? "ring-2 ring-ring ring-offset-1 ring-offset-background"
                          : "hover:scale-110",
                      )}
                      style={{ backgroundColor: c }}
                      aria-label={`选择颜色 ${c}`}
                      aria-pressed={active}
                    />
                  )
                })}
              </div>
            </div>
          </div>

          {/* 排序序号 */}
          <div className="space-y-1.5">
            <label htmlFor="cat-sort" className="text-sm font-medium">
              排序序号
            </label>
            <Input
              id="cat-sort"
              type="number"
              value={form.sort_order}
              onChange={(e) =>
                setField("sort_order", Number(e.target.value) || 0)
              }
              min={0}
            />
            <p className="text-xs text-muted-foreground">
              数字越小越靠前
            </p>
          </div>

          {/* 关键词 */}
          <div className="space-y-1.5">
            <label htmlFor="cat-keywords" className="text-sm font-medium">
              关键词
            </label>
            <Input
              id="cat-keywords"
              value={form.keywords}
              onChange={(e) => setField("keywords", e.target.value)}
              placeholder="算法,动态规划,背包"
            />
            <p className="text-xs text-muted-foreground">
              逗号分隔，用于"自动归类"按视频标题/口播稿匹配
            </p>
          </div>

          {/* 错误提示 */}
          {error && (
            <p className="text-sm text-destructive" role="alert">
              {error.message}
            </p>
          )}

          {/* 操作 */}
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={onClose}
              disabled={isSubmitting}
            >
              取消
            </Button>
            <Button
              type="submit"
              disabled={isSubmitting || !form.name.trim()}
            >
              {isSubmitting ? "保存中…" : "保存"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* 自动归类模态                                                        */
/* ------------------------------------------------------------------ */

/** 自动归类模态 Props */
interface AutoClassifyModalProps {
  /** 目标分类 */
  category: Category
  /** 关闭回调 */
  onClose: () => void
}

/**
 * 自动归类模态：获取建议列表 + 复选 + 批量确认落库。
 * @param props - 见 AutoClassifyModalProps
 */
function AutoClassifyModal({ category, onClose }: AutoClassifyModalProps) {
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<Set<string>>(new Set())

  // 获取建议列表（仅在挂载后请求一次）
  const suggestionsQuery = useQuery({
    queryKey: ["auto-classify", category.id],
    queryFn: () => fetchAutoClassifySuggestions(category.id),
    staleTime: 0,
  })

  // 确认归类 mutation
  const confirmMutation = useMutation({
    mutationFn: assignVideosToCategory,
    onSuccess: () => {
      // 刷新分类列表（更新 video_count）
      queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY })
      onClose()
    },
  })

  const suggestions = suggestionsQuery.data ?? []
  const isLoading = suggestionsQuery.isLoading
  const queryError = suggestionsQuery.error as Error | null
  const confirmError = confirmMutation.error as Error | null
  const error = queryError ?? confirmError

  /** 切换单条勾选 */
  const toggleOne = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  /** 全选 / 取消全选 */
  const toggleAll = () => {
    if (suggestions.length > 0 && selected.size === suggestions.length) {
      setSelected(new Set())
    } else {
      setSelected(new Set(suggestions.map((s) => s.aweme_id)))
    }
  }

  /** 确认归类 */
  const handleConfirm = () => {
    if (selected.size === 0) return
    confirmMutation.mutate({
      awemeIds: Array.from(selected),
      categoryId: category.id,
    })
  }

  const allChecked =
    suggestions.length > 0 && selected.size === suggestions.length

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auto-title"
    >
      <div
        className="absolute inset-0 bg-foreground/20"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="relative z-10 flex max-h-[80vh] w-full max-w-2xl flex-col rounded-lg border bg-card shadow-lg">
        {/* 头部 */}
        <div className="flex items-start justify-between border-b p-6 pb-4">
          <div className="min-w-0">
            <h2
              id="auto-title"
              className="flex items-center gap-2 text-base font-semibold tracking-tight"
            >
              <span
                className="size-3 shrink-0 rounded-full"
                style={{ backgroundColor: category.color }}
                aria-hidden="true"
              />
              <span>自动归类 · {category.name}</span>
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              按关键词匹配视频标题与口播稿，勾选后确认归类
            </p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            aria-label="关闭"
          >
            <X className="size-4" />
          </Button>
        </div>

        {/* 内容 */}
        <div className="flex-1 overflow-auto px-6 py-4">
          {isLoading ? (
            <div className="py-10 text-center text-sm text-muted-foreground">
              正在分析视频标题与口播稿…
            </div>
          ) : error ? (
            <div
              className="py-10 text-center text-sm text-destructive"
              role="alert"
            >
              加载失败：{error.message}
            </div>
          ) : suggestions.length === 0 ? (
            <div className="py-10 text-center text-sm text-muted-foreground">
              未匹配到视频。请先在「编辑」中为该分类配置关键词。
            </div>
          ) : (
            <>
              <div className="mb-3 flex items-center justify-between">
                <label className="flex cursor-pointer items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={allChecked}
                    onChange={toggleAll}
                    className="size-4 rounded border-input accent-primary"
                  />
                  全选（共 {suggestions.length} 条）
                </label>
                <span className="text-xs text-muted-foreground">
                  已选 {selected.size}
                </span>
              </div>
              <ul className="divide-y">
                {suggestions.map((s) => {
                  const checked = selected.has(s.aweme_id)
                  return (
                    <li
                      key={s.aweme_id}
                      className="flex items-start gap-3 py-3"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleOne(s.aweme_id)}
                        className="mt-1 size-4 rounded border-input accent-primary"
                      />
                      <div className="min-w-0 flex-1">
                        <p
                          className="truncate text-sm"
                          title={s.title || "(无标题)"}
                        >
                          {s.title || "(无标题)"}
                        </p>
                        <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                          <span>匹配关键词：</span>
                          <Badge variant="secondary" className="text-xs">
                            {s.matched_keyword}
                          </Badge>
                        </p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </>
          )}
        </div>

        {/* 底部 */}
        <div className="flex items-center justify-end gap-2 border-t p-6 pt-4">
          <Button
            variant="outline"
            onClick={onClose}
            disabled={confirmMutation.isPending}
          >
            取消
          </Button>
          <Button
            onClick={handleConfirm}
            disabled={
              selected.size === 0 ||
              confirmMutation.isPending ||
              isLoading ||
              !!error
            }
          >
            {confirmMutation.isPending
              ? "归类中…"
              : `确认归类（${selected.size}）`}
          </Button>
        </div>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* 主页面                                                              */
/* ------------------------------------------------------------------ */

/**
 * 分类管理页主组件。
 * 顶部标题 + 新建按钮，主体为按 sort_order 升序的分类列表（divide-y 分隔行）。
 */
export function Categories() {
  const queryClient = useQueryClient()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Category | null>(null)
  const [autoClassifyCat, setAutoClassifyCat] = useState<Category | null>(null)

  // 查询分类列表
  const { data: categories = [], isLoading, error } = useQuery({
    queryKey: CATEGORIES_KEY,
    queryFn: fetchCategories,
    staleTime: QUERY_STALE_TIME.categories,
  })

  // 创建分类
  const createMutation = useMutation({
    mutationFn: createCategory,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY })
      setFormOpen(false)
    },
  })

  // 更新分类
  const updateMutation = useMutation({
    mutationFn: updateCategory,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY })
      setFormOpen(false)
    },
  })

  // 删除分类
  const deleteMutation = useMutation({
    mutationFn: deleteCategory,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY })
    },
  })

  /** 打开新建 */
  const handleNew = () => {
    setEditing(null)
    setFormOpen(true)
  }

  /** 打开编辑 */
  const handleEdit = (cat: Category) => {
    setEditing(cat)
    setFormOpen(true)
  }

  /** 表单提交 */
  const handleFormSubmit = (data: CategoryFormData) => {
    if (editing) {
      updateMutation.mutate({ id: editing.id, body: data })
    } else {
      createMutation.mutate(data)
    }
  }

  /** 删除分类（带确认） */
  const handleDelete = (cat: Category) => {
    if (
      !window.confirm(
        `确定删除分类「${cat.name}」？\n该分类下的视频关联将一并移除，操作不可撤销。`,
      )
    ) {
      return
    }
    deleteMutation.mutate(cat.id)
  }

  /** 打开自动归类 */
  const handleAutoClassify = (cat: Category) => {
    setAutoClassifyCat(cat)
  }

  // 错误聚合：列表 / 表单 / 删除
  const formError =
    (createMutation.error as Error | null) ??
    (updateMutation.error as Error | null)
  const deleteError = deleteMutation.error as Error | null
  const listError = error as Error | null

  return (
    <div className="mx-auto max-w-5xl px-6 py-10">
      {/* 顶部 */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">分类管理</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            管理视频分类、关键词规则，按规则一键归类
          </p>
        </div>
        <Button onClick={handleNew}>
          <Plus className="size-4" />
          新建分类
        </Button>
      </div>

      {/* 错误提示（列表/删除） */}
      {(listError || deleteError) && (
        <div
          className="mt-4 rounded-md border border-destructive/30 bg-destructive/5 px-4 py-2 text-sm text-destructive"
          role="alert"
        >
          {listError?.message ?? deleteError?.message}
        </div>
      )}

      {/* 列表 */}
      <div className="mt-6">
        {isLoading ? (
          <div className="py-12 text-center text-sm text-muted-foreground">
            加载中…
          </div>
        ) : categories.length === 0 ? (
          <div className="py-12 text-center">
            <p className="text-sm text-muted-foreground">暂无分类</p>
            <p className="mt-1 text-xs text-muted-foreground">
              点击右上角「新建分类」开始
            </p>
          </div>
        ) : (
          <ul role="list" className="divide-y border-y">
            {categories.map((cat) => (
              <CategoryRow
                key={cat.id}
                category={cat}
                onEdit={handleEdit}
                onDelete={handleDelete}
                onAutoClassify={handleAutoClassify}
                isDeleting={
                  deleteMutation.isPending &&
                  deleteMutation.variables === cat.id
                }
              />
            ))}
          </ul>
        )}
      </div>

      {/* 新建/编辑模态（仅打开时挂载） */}
      {formOpen && (
        <CategoryFormModal
          initial={editing}
          onClose={() => setFormOpen(false)}
          onSubmit={handleFormSubmit}
          isSubmitting={
            createMutation.isPending || updateMutation.isPending
          }
          error={formError}
        />
      )}

      {/* 自动归类模态（仅打开时挂载） */}
      {autoClassifyCat && (
        <AutoClassifyModal
          category={autoClassifyCat}
          onClose={() => setAutoClassifyCat(null)}
        />
      )}
    </div>
  )
}

export default Categories
