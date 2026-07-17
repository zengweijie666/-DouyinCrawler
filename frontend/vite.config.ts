/**
 * 文件名: vite.config.ts
 * 创建时间: 2026-07-17
 * 作者: MediaCrawler2Script
 * 功能描述: Vite 构建配置。
 *   - React 插件
 *   - path alias: '@' -> './src'
 *   - 开发代理: /api /media /scripts 转发到后端 http://localhost:8000
 */
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/media': 'http://localhost:8000',
      '/scripts': 'http://localhost:8000',
    },
  },
})
