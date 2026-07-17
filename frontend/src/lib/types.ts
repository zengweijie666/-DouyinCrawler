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
