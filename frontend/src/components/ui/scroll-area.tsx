/**
 * 文件名: src/components/ui/scroll-area.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 滚动区域组件（简单实现，div + overflow-auto）。
 *   - 不引入 Radix ScrollArea，保持轻量
 *   - 滚动条样式由全局 index.css 统一收敛
 */
import * as React from "react"
import { cn } from "@/lib/utils"

export interface ScrollAreaProps
  extends React.HTMLAttributes<HTMLDivElement> {
  /** 视口高度，默认 100% */
  viewportClassName?: string
}

/**
 * 滚动区域容器。
 * @param props - 继承原生 div 属性，扩展 viewportClassName
 */
const ScrollArea = React.forwardRef<HTMLDivElement, ScrollAreaProps>(
  ({ className, children, viewportClassName, ...props }, ref) => (
    <div
      ref={ref}
      className={cn("relative overflow-hidden", className)}
      {...props}
    >
      <div
        className={cn(
          "h-full w-full overflow-auto [scrollbar-width:thin]",
          viewportClassName,
        )}
      >
        {children}
      </div>
    </div>
  ),
)
ScrollArea.displayName = "ScrollArea"

export { ScrollArea }
