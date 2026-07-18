/**
 * 文件名: src/lib/api.ts
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: HTTP 客户端与数据请求层。
 *   - axios 实例，baseURL '/api'（开发环境经 Vite proxy 转发到后端 :8000）
 *   - 请求/响应拦截器：统一错误处理与日志
 *   - TanStack QueryClient 创建与导出
 */
import axios, { type AxiosError, type AxiosResponse } from "axios"
import { QueryClient } from "@tanstack/react-query"

/** axios 实例，统一 baseURL 与超时 */
export const apiClient = axios.create({
  baseURL: "/api",
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
})

/** 请求拦截器：可在此注入鉴权头等 */
apiClient.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    return Promise.reject(error)
  },
)

/** 响应拦截器：统一错误归一化 */
apiClient.interceptors.response.use(
  (response: AxiosResponse) => {
    return response
  },
  (error: AxiosError<{ detail?: string; message?: string }>) => {
    // 归一化错误信息，便于上层展示
    const status = error.response?.status ?? 0
    const detail =
      error.response?.data?.detail ??
      error.response?.data?.message ??
      error.message ??
      "请求失败"
    console.error(`[api] ${status} ${error.config?.url ?? ""}:`, detail)
    return Promise.reject(
      Object.assign(new Error(detail), { status, original: error }),
    )
  },
)

/** 查询缓存时间分级配置 */
export const QUERY_STALE_TIME = {
  stats: 5 * 60 * 1000, // 5 分钟(概览统计低频变更)
  creators: 5 * 60 * 1000, // 5 分钟(博主列表)
  categories: 10 * 60 * 1000, // 10 分钟(分类列表极少变更)
  videoDetail: 60 * 1000, // 1 分钟(视频详情)
  videoList: 30 * 1000, // 30 秒(视频列表,默认值)
} as const

/** crawl-status 轮询 query 的 GC 时间(较短,切走后快速释放) */
export const CRAWL_STATUS_GC_TIME = 30 * 1000

/**
 * 创建并导出 TanStack Query 客户端。
 * - staleTime 30s：避免短时间重复请求(视频列表默认值)
 * - gcTime 5 分钟：未被观察的缓存保留时长
 * - retry 1：失败重试一次
 * - refetchOnWindowFocus false：工具型应用，切窗不主动刷新
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30 * 1000,
      gcTime: 5 * 60 * 1000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})
