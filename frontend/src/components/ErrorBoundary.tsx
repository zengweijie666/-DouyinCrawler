/**
 * 文件名: src/components/ErrorBoundary.tsx
 * 创建时间: 2026-07-18
 * 作者: MediaCrawler2Script
 * 功能描述: 全局错误边界组件。
 *   - 捕获子组件渲染异常,避免全站白屏
 *   - 显示 fallback UI:错误图标 + 错误简述 + "重试"按钮
 *   - "重试"按钮重置内部 state,触发子组件重新渲染
 *   - 遵循 impeccable 约束:纯色卡片,无渐变文字/玻璃态/侧条纹
 */
import { Component, type ErrorInfo, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { AlertCircle, Home, RotateCcw } from "lucide-react"

interface Props {
  children: ReactNode
}

interface State {
  hasError: boolean
  error: Error | null
}

/**
 * 错误边界:捕获渲染异常显示 fallback。
 * @param props.children - 子组件
 */
export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error("[ErrorBoundary] 捕获渲染异常:", error, errorInfo)
  }

  /** 重试:重置 state 触发子组件重新渲染 */
  handleRetry = (): void => {
    this.setState({ hasError: false, error: null })
  }

  render(): ReactNode {
    if (!this.state.hasError) {
      return this.props.children
    }
    const message = this.state.error?.message || "未知错误"
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <div className="w-full max-w-md space-y-4 rounded-lg border bg-card p-6 text-center shadow-sm">
          <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-destructive/10">
            <AlertCircle className="size-6 text-destructive" aria-hidden="true" />
          </div>
          <div className="space-y-1.5">
            <h1 className="text-lg font-semibold text-foreground">页面出错了</h1>
            <p className="text-sm text-muted-foreground">
              渲染过程中发生异常,请尝试重试。
            </p>
          </div>
          <pre className="max-h-32 overflow-auto rounded bg-muted p-3 text-left text-xs text-muted-foreground">
            {message}
          </pre>
          <div className="flex items-center justify-center gap-3">
            <button
              type="button"
              onClick={this.handleRetry}
              className="inline-flex items-center justify-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <RotateCcw className="size-4" aria-hidden="true" />
              重试
            </button>
            <Link
              to="/"
              className="inline-flex items-center justify-center gap-2 rounded-md border border-input bg-background px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Home className="size-4" aria-hidden="true" />
              返回首页
            </Link>
          </div>
        </div>
      </div>
    )
  }
}

export default ErrorBoundary
