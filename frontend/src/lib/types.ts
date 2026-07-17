/**
 * 文件名: src/lib/types.ts
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 全局 TypeScript 类型定义。
 *   - Creator: 博主
 *   - VideoBrief / VideoDetail: 视频摘要 / 视频详情
 *   - Category: 分类
 *   - Stats: 概览统计
 *   - PaginatedResponse: 分页响应
 *   - SearchResult: 检索结果
 *   - CrawlStatus / CrawlTask: 前端触发博主抓取任务状态与任务结构
 */

/** 博主 */
export interface Creator {
  creator_hash: string
  sec_user_id: string
  nickname: string
  avatar_url: string
  signature: string
  video_count: number
  total_liked_count: number
  first_crawl_ts: number
  last_crawl_ts: number
}

/** 视频摘要 */
export interface VideoBrief {
  aweme_id: string
  title: string
  cover_url: string
  creator_hash: string
  nickname: string
  liked_count: string
  create_time: number
  has_script: boolean
  has_video: boolean
  is_favorite: boolean
}

/** 视频详情 */
export interface VideoDetail extends VideoBrief {
  desc: string
  collected_count: string
  comment_count: string
  share_count: string
  aweme_url: string
  script_content?: string
  categories: string[]
}

/** 分类 */
export interface Category {
  id: number
  name: string
  color: string
  sort_order: number
  keywords?: string
  video_count: number
}

/** 自动归类建议条目（对应后端 AutoClassifyResult） */
export interface AutoClassifySuggestion {
  /** 视频 ID */
  aweme_id: string
  /** 视频标题 */
  title: string
  /** 命中的关键词（首个匹配） */
  matched_keyword: string
}

/** 概览统计 */
export interface Stats {
  creator_count: number
  video_count: number
  total_script_chars: number
  total_video_seconds: number
  recent_7d_count: number
}

/** 分页响应 */
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

/** 检索结果 */
export interface SearchResult {
  aweme_id: string
  title: string
  snippet: string
  creator_hash: string
  nickname: string
  score: number
}

/** 抓取任务状态：running 运行中 / done 完成 / failed 失败 / interrupted 因服务重启中断 */
export type CrawlStatus = "running" | "done" | "failed" | "interrupted"

/** 抓取任务（对应后端 CrawlTask 结构） */
export interface CrawlTask {
  /** 任务 ID（uuid4） */
  task_id: string
  /** 博主主页 URL */
  url: string
  /** 抖音 sec_user_id */
  sec_user_id: string
  /** 任务状态 */
  status: CrawlStatus
  /** 本次已抓取视频数（基线差值法：当前 aweme 总数 - baseline_count） */
  crawled_count: number
  /** 任务启动时 aweme 表总数（基线） */
  baseline_count: number
  /** 任务启动时间（unix 秒） */
  started_at: number
  /** 任务结束时间（unix 秒，未结束为 null） */
  finished_at: number | null
  /** 失败时的错误信息（无错误为 null） */
  error: string | null
}
