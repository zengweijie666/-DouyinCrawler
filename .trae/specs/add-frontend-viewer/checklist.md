# Checklist

## 数据模型
- [x] creator 表已创建,含 creator_hash(PK)/sec_user_id/nickname/avatar_url/signature/video_count/total_liked_count/first_crawl_ts/last_crawl_ts
- [x] category 表已创建,含 id/name/color/sort_order/keywords(自动归类规则)
- [x] aweme_category 关联表已创建(aweme_id + category_id 联合主键)
- [x] favorite 表已创建(aweme_id PK + created_ts)
- [x] FTS5 虚拟表已建(索引 aweme.title + script.content),含插入/更新/删除触发器
- [x] 迁移脚本可从 aweme 表聚合生成 creator 数据,幂等可重跑
- [x] 迁移脚本在现有 douyin.db 上运行成功,creator 行数与 aweme 表中不同 creator_hash 数量一致

## 后端 API
- [x] FastAPI 应用可启动(uvicorn backend.app:app),访问 /docs 返回 OpenAPI 文档
- [x] GET /api/creators 返回博主列表(按 video_count 降序)
- [x] GET /api/creators/{id} 返回博主详情及其视频列表
- [x] GET /api/videos 支持分页 + 筛选(creator_id/category_id/favorite) + 排序(latest/popular/chars)
- [x] GET /api/videos/{id} 返回视频详情(含口播稿 content)
- [x] GET /api/videos/{id}/stream 支持 HTTP Range 请求,可流式播放本地 mp4
- [x] POST/PUT/DELETE /api/categories 实现分类 CRUD
- [x] POST /api/videos/{id}/categories 实现视频归类(多对多)
- [x] GET /api/search?q=关键词 返回匹配视频(标题+口播稿),含高亮片段
- [x] POST/DELETE /api/favorites/{aweme_id} 实现收藏/取消收藏
- [x] GET /api/stats 返回概览统计(博主数/视频数/总字数/总时长/近7天抓取数)
- [x] GET /api/export/video-list 返回 CSV(当前筛选结果)
- [x] GET /api/export/script/{aweme_id} 返回口播稿 txt
- [x] 后端单元测试(test_api.py)通过

## 前端
- [x] Vite + React + TypeScript 项目可启动(npm run dev)
- [x] Tailwind CSS + shadcn/ui 配置完成,设计令牌使用 OKLCH(近白背景/墨色文字/抖音红强调色)
- [x] 正文对比度 ≥4.5:1,无渐变文字/侧条纹边框/默认玻璃态/统一卡片网格/眉标滥用
- [x] AppShell 布局响应式(桌面三栏/移动单栏)
- [x] 概览页(/)展示统计 + 最近视频,未使用 hero-metric 模板
- [x] 博主列表页(/creators)网格响应式,按视频数降序
- [x] 博主详情页(/creators/:id)展示博主信息 + 视频列表
- [x] 视频库页(/videos)卡片网格 + 侧边栏筛选(博主/分类/收藏/排序) + 顶部搜索(debounce 300ms)
- [x] 视频详情页(/videos/:id)三栏布局:播放器(支持流式播放/进度/倍速) + 口播稿(行高1.6/行宽72ch) + 元信息/收藏/导出
- [x] 分类管理页(/categories)CRUD + 关键词规则 + 一键自动归类
- [x] 所有动画含 prefers-reduced-motion 降级
- [x] 前端构建(npm run build)成功,产物可由 FastAPI 静态托管

## 端到端
- [x] 单一命令启动后端即可访问完整应用(FastAPI 托管前端 + API)
- [x] 5 个页面均可访问且数据正常加载
- [x] 视频可在线播放(本地 mp4 流式)
- [x] 口播稿可阅读与复制
- [x] 全文搜索返回正确结果并高亮
- [x] 分类筛选/归类/自动归类功能可用
- [x] 收藏/取消收藏即时生效
- [x] 导出 CSV/txt 功能可用
- [x] 记录.md 与 README 已更新启动方式
