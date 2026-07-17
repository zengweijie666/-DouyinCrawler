/**
 * 文件名: src/lib/utils.ts
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 通用工具函数。
 *   - cn: 合并 className，解决 Tailwind class 冲突（clsx + tailwind-merge）
 *   - formatTimestamp: 时间戳 -> "YYYY-MM-DD" 本地日期
 *   - formatCount: 数值/字符串 -> 中文友好（万、亿），保留 1 位小数
 *   - formatDuration: 秒数 -> "H:MM:SS" 或 "M:SS" 时长
 */
import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

/**
 * 合并多个 className，自动去重并解决 Tailwind 冲突。
 * @param inputs - 任意数量的 className 值（字符串/对象/数组）
 * @returns 合并后的 className 字符串
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}

/**
 * 将时间戳格式化为本地日期字符串（YYYY-MM-DD）。
 * @param ts - 秒或毫秒级时间戳；非法值返回 "-"
 */
export function formatTimestamp(ts: number): string {
  if (!ts || ts <= 0) return "-"
  // 后端 create_time 一般为秒级；自动兼容毫秒级
  const ms = ts > 1e12 ? ts : ts * 1000
  const d = new Date(ms)
  if (Number.isNaN(d.getTime())) return "-"
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, "0")
  const day = String(d.getDate()).padStart(2, "0")
  return `${y}-${m}-${day}`
}

/**
 * 将数值或字符串数字格式化为中文友好的简写。
 *   - < 10000: 原样
 *   - < 100000000: "X.X万"
 *   - >= 100000000: "X.X亿"
 * @param value - 数值或字符串数字
 * @returns 格式化后的字符串；非法输入返回 "0"
 */
export function formatCount(value: string | number): string {
  const n = typeof value === "string" ? Number.parseFloat(value) : value
  if (!Number.isFinite(n) || n < 0) return "0"
  if (n < 10000) return String(n)
  if (n < 100000000) {
    const wan = n / 10000
    return `${wan.toFixed(wan >= 100 ? 0 : 1)}万`
  }
  const yi = n / 100000000
  return `${yi.toFixed(yi >= 100 ? 0 : 1)}亿`
}

/**
 * 将秒数格式化为时长字符串。
 *   - < 3600: "M:SS"
 *   - >= 3600: "H:MM:SS"
 * @param seconds - 视频时长（秒）
 * @returns 格式化后的时长；非法输入返回 "-"
 */
export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return "-"
  const total = Math.floor(seconds)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const pad = (x: number) => String(x).padStart(2, "0")
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}
