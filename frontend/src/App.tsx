/**
 * 文件名: src/App.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 应用根组件。
 *   - QueryClientProvider 包裹 TanStack Query
 *   - BrowserRouter 启用路由
 *   - AppShell 作为布局路由，子路由通过 Outlet 渲染
 *   - 路由级 lazy import + Suspense 懒加载,首屏只加载 Overview chunk
 *   - 路由: / /creators /creators/:id /videos /videos/:id /categories
 */
import { lazy, Suspense } from "react"
import { QueryClientProvider } from "@tanstack/react-query"
import {
  BrowserRouter,
  Route,
  Routes,
} from "react-router-dom"
import { AppShell } from "@/components/AppShell"
import { ErrorBoundary } from "@/components/ErrorBoundary"
import { queryClient } from "@/lib/api"
import Overview from "@/pages/Overview"

// 路由级懒加载: 首屏不加载这些 chunk, 按访问路径动态加载
const Creators = lazy(() => import("@/pages/Creators"))
const CreatorDetail = lazy(() => import("@/pages/CreatorDetail"))
const Videos = lazy(() => import("@/pages/Videos"))
const VideoDetail = lazy(() => import("@/pages/VideoDetail"))
const Categories = lazy(() => import("@/pages/Categories"))

/** Suspense fallback: 与全局加载样式一致 */
function RouteFallback() {
  return (
    <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
      加载中…
    </div>
  )
}

function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            {/* AppShell 作为布局路由，所有页面共用骨架 */}
            <Route element={<AppShell />}>
              <Route index element={<Overview />} />
              <Route
                path="creators"
                element={
                  <Suspense fallback={<RouteFallback />}>
                    <Creators />
                  </Suspense>
                }
              />
              <Route
                path="creators/:id"
                element={
                  <Suspense fallback={<RouteFallback />}>
                    <CreatorDetail />
                  </Suspense>
                }
              />
              <Route
                path="videos"
                element={
                  <Suspense fallback={<RouteFallback />}>
                    <Videos />
                  </Suspense>
                }
              />
              <Route
                path="videos/:id"
                element={
                  <Suspense fallback={<RouteFallback />}>
                    <VideoDetail />
                  </Suspense>
                }
              />
              <Route
                path="categories"
                element={
                  <Suspense fallback={<RouteFallback />}>
                    <Categories />
                  </Suspense>
                }
              />
              {/* 兜底：未匹配路由回概览 */}
              <Route path="*" element={<Overview />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  )
}

export default App
