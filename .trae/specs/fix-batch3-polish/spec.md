# 第三批优化: 低优先级打磨项 Spec

## Why
前两批已修复 24 个高/中优先级问题(安全 / 数据正确性 / 性能 / 交互),第三批聚焦低优先级打磨项,共 9 项。这些不影响功能正确性,但能提升加载性能、可观测性与可维护性,适合作为收尾批次。

## What Changes

### 前端加载性能
- **路由级 lazy import**: `App.tsx` 6 个页面用 `React.lazy` + `Suspense` 懒加载,首屏只加载 Overview chunk
- **Vite manualChunks 拆包**: `vite.config.ts` 配置 `manualChunks`,将 react / react-dom / react-router / tanstack-query / lucide-react 各拆独立 chunk,避免单 vendor bundle 过大
- **构建产物从单 408KB JS 拆为多个小 chunk**,首屏 Overview chunk 应 < 100KB(gzip 后)

### 后端性能与可观测性
- **GZip 压缩中间件**: `app.py` 启用 `GZipMiddleware(minimum_size=1024)`,压缩 API JSON 与静态文本响应
- **静态资源缓存头**: `/assets/*` 设 `Cache-Control: public, max-age=31536000, immutable`(Vite hash 命名可长期缓存);`/`(index.html) 设 `Cache-Control: no-cache`(始终校验)
- **API 请求 ID 中间件**: 注入 `X-Request-ID` 响应头(优先复用客户端传入,否则 uuid4),日志中打印 request_id 便于关联
- **Stats.total_video_seconds 真实计算**: `stats.py` 用 ffprobe 扫描 `data/media/{aweme_id}/video.mp4` 累加时长,结果缓存到内存避免重复扫描

### 数据一致性
- **migrate 事务化**: `migrate.py` `migrate_creators` + `sync_fts` 包在同一事务内,失败回滚
- **main.py 异常保留原因**: `async_cleanup` 与 `_generate_scripts_for_downloaded_videos` 的 `except` 改用 `logger.exception` 记录完整堆栈
- **transcriber VAD/beam_size 配置化**: `transcriber.py` 从 `config.WHISPER_BEAM_SIZE` 与 `config.WHISPER_VAD_FILTER` 读取,默认值保持 5 / True
- **douyin_store.jsonl 写入加锁**: `_write_jsonl` 用模块级 `asyncio.Lock` 保护并发追加,避免多任务交叉写入乱行

## Impact
- Affected specs: 无
- Affected code:
  - `frontend/src/App.tsx`(lazy import + Suspense)
  - `frontend/vite.config.ts`(manualChunks)
  - `backend/app.py`(GZip + 缓存头 + X-Request-ID 中间件)
  - `backend/routers/stats.py`(total_video_seconds)
  - `backend/migrate.py`(事务化)
  - `main.py`(logger.exception)
  - `script/transcriber.py`(配置化)
  - `config/base_config.py`(WHISPER_BEAM_SIZE / WHISPER_VAD_FILTER)
  - `store/douyin_store.py`(jsonl 锁)

## ADDED Requirements

### Requirement: 路由级代码分割
系统 SHALL 用 `React.lazy` + `Suspense` 懒加载 `App.tsx` 中 6 个路由组件,首屏只加载 Overview chunk,其余路由按需加载。

#### Scenario: 首屏加载
- **WHEN** 用户访问 `/`
- **THEN** 只下载 Overview 相关 chunk,不下载 Videos / Creators / Categories 等

### Requirement: Vite manualChunks 拆包
系统 SHALL 在 `vite.config.ts` `build.rollupOptions.output.manualChunks` 中将 vendor 库(react / react-dom / react-router / tanstack-query / lucide-react)拆分为独立 chunk。

#### Scenario: 构建产物
- **WHEN** 运行 `npm run build`
- **THEN** `dist/assets/` 包含多个独立 chunk,而非单个 408KB JS

### Requirement: GZip 压缩中间件
系统 SHALL 启用 `GZipMiddleware(minimum_size=1024)`,对响应体 > 1KB 的 JSON / 文本自动 gzip 压缩。

#### Scenario: 大 JSON 响应
- **WHEN** 请求 `/api/videos?page=1&page_size=20`,Accept-Encoding 含 gzip
- **THEN** 响应 Content-Encoding: gzip,大小显著缩小

### Requirement: 静态资源缓存头
系统 SHALL 对 `/assets/*` 路径设 `Cache-Control: public, max-age=31536000, immutable`(Vite hash 命名可长期缓存),对根路由 `/`(index.html)设 `Cache-Control: no-cache`。

#### Scenario: 二次访问 assets
- **WHEN** 浏览器再次加载 `/assets/index-abc123.js`
- **THEN** 直接用本地缓存,不发请求(max-age=1 年, immutable)

### Requirement: API 请求 ID 中间件
系统 SHALL 为每个响应注入 `X-Request-ID` 头(优先复用客户端 `X-Request-ID`,否则生成 uuid4),并在异常日志中打印该 ID 便于关联。

#### Scenario: 客户端传 ID
- **WHEN** 请求头含 `X-Request-ID: abc-123`
- **THEN** 响应头 `X-Request-ID: abc-123`

#### Scenario: 客户端未传
- **WHEN** 请求头不含 `X-Request-ID`
- **THEN** 响应头 `X-Request-ID: <uuid4>`

### Requirement: Stats.total_video_seconds 真实计算
系统 SHALL 用 ffprobe 扫描 `data/media/{aweme_id}/video.mp4` 累加视频时长,结果缓存在模块级变量(进程生命周期内有效),避免每次请求重复扫描。

#### Scenario: 首次请求 stats
- **WHEN** GET /api/stats
- **THEN** total_video_seconds 返回所有本地视频时长总和(秒)

#### Scenario: 二次请求 stats
- **WHEN** 再次 GET /api/stats
- **THEN** 用缓存,不重复调 ffprobe

### Requirement: migrate 事务化
系统 SHALL 在 `migrate.py` `_run` 中用 `BEGIN; ... COMMIT;` 包裹 `migrate_creators` + `sync_fts`,失败 ROLLBACK。

#### Scenario: 迁移失败
- **WHEN** sync_fts 抛异常
- **THEN** migrate_creators 的写入也回滚,数据库保持迁移前状态

### Requirement: main.py 异常保留原因
系统 SHALL 在 `_generate_scripts_for_downloaded_videos` 与 `async_cleanup` 的 except 分支用 `utils.logger.exception(...)` 记录完整堆栈,不再用 print 吞掉错误。

#### Scenario: 转写失败
- **WHEN** 某视频转口播稿抛异常
- **THEN** logs/app.log 含完整 traceback,而非单行 error message

### Requirement: transcriber VAD/beam_size 配置化
系统 SHALL 从 `config.WHISPER_BEAM_SIZE`(默认 5)与 `config.WHISPER_VAD_FILTER`(默认 True)读取 transcribe 参数,允许通过 .env 调整。

#### Scenario: .env 调整 beam_size
- **WHEN** `.env` 配置 `WHISPER_BEAM_SIZE=1`
- **THEN** transcribe 调用 `model.transcribe(..., beam_size=1)`,速度更快

### Requirement: jsonl 写入加锁
系统 SHALL 用模块级 `asyncio.Lock` 保护 `_write_jsonl` 的并发追加,避免多任务交叉写入导致行混乱。

#### Scenario: 并发写 jsonl
- **WHEN** 抓取评论与作品同时触发 _write_jsonl
- **THEN** 每行完整写入,不交叉

## MODIFIED Requirements
无

## REMOVED Requirements
无
