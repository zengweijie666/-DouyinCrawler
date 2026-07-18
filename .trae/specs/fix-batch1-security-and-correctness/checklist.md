# Checklist

## 安全
- [x] CORS allow_origins 为显式白名单,不含 `*`
- [x] 所有 aweme_id 路径参数路由有正则校验 `^\d{6,25}$`
- [x] `/api/videos/../../etc/passwd` 返回 400
- [x] 全局异常处理器不返回 `error` 字段(异常字符串),仅返回 `detail` 与 `trace_id`
- [x] `spa_fallback` 对 `media/`/`scripts/`/`assets/` 前缀返回 404,不被 SPA 吞掉
- [x] `/media/nonexistent.mp4` 返回 404 而非 HTML

## 数据正确性
- [x] `_save_aweme_to_sqlite` 的 ON CONFLICT UPDATE 包含 liked_count/collected_count/comment_count/share_count/cover_url/video_download_url/nickname 等全字段
- [x] `save_creator` 不再是空实现,从 author 字段提取 sec_uid/avatar/signature 落库
- [x] 抓取新博主后 creator 表 sec_user_id/avatar_url 不为空
- [x] 重复抓取同一视频,liked_count 等字段被新值覆盖

## 子进程管理
- [x] `start_crawl` 启动子进程时 stdout/stderr 重定向到 `logs/crawl_{task_id}.log`
- [x] `logs/crawl_{task_id}.log` 文件有子进程输出内容
- [x] `_watcher` 实现 30min 超时,超时后 terminate 并标记 failed
- [x] 任务结束后 `_processes` 字典清理该 task_id 的句柄
- [x] `is_running` 不调用任何 await(纯同步)

## 视频流 Range
- [x] 无 Range 头请求 `/api/videos/{id}/stream` 返回 200
- [x] 带 `Range: bytes=0-1023` 请求返回 206
- [x] 206 响应含 `Content-Range: bytes 0-1023/{total}` 头
- [x] 206 响应含 `Accept-Ranges: bytes` 头
- [x] 前端 `<video>` 可拖动进度条无需重新下载

## SQLite
- [x] `PRAGMA journal_mode` 返回 `wal`
- [x] `PRAGMA busy_timeout` 返回 `5000`
- [x] 后端连接初始化时执行 WAL/busy_timeout/synchronous=NORMAL

## 前端
- [x] `VideoCard` 有 `useEffect` 同步 `video.is_favorite` prop
- [x] 父组件刷新传入新 is_favorite 时,卡片星标状态正确
- [x] `ErrorBoundary` 组件已创建,实现 getDerivedStateFromError + componentDidCatch
- [x] `App.tsx` 在 BrowserRouter 外层包裹 ErrorBoundary
- [x] 渲染异常时显示 fallback UI 而非白屏
- [x] fallback UI 含"重试"按钮
- [x] `npx tsc -b` 通过
- [x] `npm run build` 产物正常

## 回归
- [x] `.venv\Scripts\python.exe -m pytest tests/ -v` 全部通过
- [x] `/api/stats` 返回 200
- [x] `/api/videos/7619563477673233706` 返回 200
- [x] `/api/search?q=华为` 返回 200 + 结果
- [x] `/api/creators` 返回 200 + 博主列表
- [x] `记录.md` 已追加第一批优化记录
- [x] git commit 完成
