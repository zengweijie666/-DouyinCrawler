/**
 * 文件名: src/App.tsx
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: 应用根组件。
 *   - QueryClientProvider 包裹 TanStack Query
 *   - BrowserRouter 启用路由
 *   - AppShell 作为布局路由，子路由通过 Outlet 渲染
 *   - 路由: / /creators /creators/:id /videos /videos/:id /categories
 */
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
import Creators from "@/pages/Creators"
import CreatorDetail from "@/pages/CreatorDetail"
import Videos from "@/pages/Videos"
import VideoDetail from "@/pages/VideoDetail"
import Categories from "@/pages/Categories"

function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            {/* AppShell 作为布局路由，所有页面共用骨架 */}
            <Route element={<AppShell />}>
              <Route index element={<Overview />} />
              <Route path="creators" element={<Creators />} />
              <Route path="creators/:id" element={<CreatorDetail />} />
              <Route path="videos" element={<Videos />} />
              <Route path="videos/:id" element={<VideoDetail />} />
              <Route path="categories" element={<Categories />} />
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
