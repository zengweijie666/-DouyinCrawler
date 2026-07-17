/**
 * 文件名: src/components/ui/separator.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 分隔线组件（简单实现，div + border）。
 *   - 支持 horizontal/vertical 方向
 *   - 克制边框色，无装饰条纹
 */
import * as React from "react"
import { cn } from "@/lib/utils"

export interface SeparatorProps extends React.HTMLAttributes<HTMLDivElement> {
  /** 方向：水平/垂直 */
  orientation?: "horizontal" | "vertical"
  /** 是否仅作装饰（无障碍） */
  decorative?: boolean
}

/**
 * 分隔线。
 * @param props - orientation 默认 horizontal，decorative 默认 true
 */
const Separator = React.forwardRef<HTMLDivElement, SeparatorProps>(
  (
    { className, orientation = "horizontal", decorative = true, ...props },
    ref,
  ) => (
    <div
      ref={ref}
      role={decorative ? "none" : "separator"}
      aria-orientation={decorative ? undefined : orientation}
      className={cn(
        "shrink-0 bg-border",
        orientation === "horizontal" ? "h-px w-full" : "h-full w-px",
        className,
      )}
      {...props}
    />
  ),
)
Separator.displayName = "Separator"

export { Separator }
