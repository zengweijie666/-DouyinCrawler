# Checklist - 第三批优化

## 前端加载性能
- [x] Task 1: 路由 lazy import + manualChunks
  - [x] App.tsx 5 个页面改为 React.lazy (Overview 保持同步加载)
  - [x] Suspense fallback 已包裹路由(RouteFallback 组件)
  - [x] vite.config.ts manualChunks 配置 react/router/query/icons 独立 chunk
  - [x] `npx tsc -b` 退出码 0
  - [x] `npm run build` 产物含 14 个 chunk(原 1 个 408KB → 多个 5-181KB)

## 后端性能与可观测性
- [x] Task 2: GZip 压缩中间件
  - [x] GZipMiddleware(minimum_size=1024) 已启用
  - [x] curl `/api/videos?page=1&page_size=20` 响应含 content-encoding: gzip + vary: Accept-Encoding
- [x] Task 3: 静态资源缓存头
  - [x] /assets/* 响应 Cache-Control: public, max-age=31536000, immutable
  - [x] / 响应 Cache-Control: no-cache
- [x] Task 4: API 请求 ID 中间件
  - [x] 客户端传 X-Request-ID 时响应头原样返回(test-123-fixed)
  - [x] 未传时响应头含 uuid4
  - [x] 异常处理器复用 request_id 作为 trace_id
- [x] Task 5: Stats.total_video_seconds 真实计算
  - [x] _find_ffmpeg_binary 优先 PATH 回退 imageio-ffmpeg
  - [x] _probe_video_duration 用 ffmpeg -i + 正则解析 Duration
  - [x] 模块级 _video_seconds_cache + asyncio.Lock 双重检查
  - [x] /api/stats 返回 total_video_seconds=49375(约 13.7 小时真实视频时长)

## 数据一致性
- [x] Task 6: migrate 事务化
  - [x] migrate_creators 移除内部 commit
  - [x] sync_fts 移除内部 commit
  - [x] _run 中 BEGIN/COMMIT/ROLLBACK 包裹
- [x] Task 7: main.py 异常保留原因
  - [x] _generate_scripts_for_downloaded_videos except 改用 logger.exception
  - [x] async_cleanup 两处 print 改用 logger.exception
- [x] Task 8: transcriber VAD/beam_size 配置化
  - [x] config/base_config.py 加 WHISPER_BEAM_SIZE=5 / WHISPER_VAD_FILTER=True
  - [x] transcriber.py 从 config 读取
  - [x] .env.example 追加两项(含注释)
- [x] Task 9: jsonl 写入加锁
  - [x] _jsonl_lock 模块级 asyncio.Lock
  - [x] _write_jsonl 用 async with _jsonl_lock 包裹

## 全量回归
- [x] Task 10: 回归 + 文档 + commit
  - [x] pytest tests/ -v 19 passed in 50.76s
  - [x] uvicorn 启动,curl 5 项验证全部通过
  - [x] npm run build 产物正常(14 个 chunk)
  - [x] 记录.md 已更新
  - [x] git commit 完成
