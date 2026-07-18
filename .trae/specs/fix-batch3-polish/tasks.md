# Tasks

- [x] Task 1: 前端首屏 JS 拆分(路由 lazy import + manualChunks)
  - [x] SubTask 1.1: 修改 `frontend/src/App.tsx`:
    - import `lazy` 与 `Suspense` from react
    - 6 个页面 import 改为 `lazy(() => import("@/pages/XXX"))`
    - AppShell 仍正常 import(布局路由必须同步加载)
    - 在 `<Route element={<AppShell />}>` 内层包 `<Suspense fallback={<div>加载中…</div>}>`
  - [x] SubTask 1.2: 修改 `frontend/vite.config.ts` 追加 `build.rollupOptions.output.manualChunks`:
    - 显式函数: `react`/`react-dom` → 'react-vendor', `react-router*` → 'router-vendor', `@tanstack/*` → 'query-vendor', `lucide-react` → 'icons-vendor'
  - [x] SubTask 1.3: 验证:`npx tsc -b` 通过;`npm run build` 产物 dist/assets 包含 14 个 chunk;react-vendor 181KB / index 92KB / 各路由 5-15KB

- [x] Task 2: 后端 GZip 压缩中间件
  - [x] SubTask 2.1: 修改 `backend/app.py`:
    - import `from fastapi.middleware.gzip import GZipMiddleware`
    - 在 CORS 之后加 `app.add_middleware(GZipMiddleware, minimum_size=1024)`
  - [x] SubTask 2.2: 验证:curl `/api/videos?page=1&page_size=20` 响应头含 `content-encoding: gzip` + `vary: Accept-Encoding`

- [x] Task 3: 静态资源缓存头
  - [x] SubTask 3.1: 修改 `backend/app.py` 加 `@app.middleware("http")` 中间件:
    - `/assets/*` 路径设 `Cache-Control: public, max-age=31536000, immutable`
    - 根路径 `/` 设 `Cache-Control: no-cache`
  - [x] SubTask 3.2: 验证:curl `-I /assets/react-vendor-XXX.js` 含 `cache-control: public, max-age=31536000, immutable`;curl `-I /` 含 `cache-control: no-cache`

- [x] Task 4: API 请求 ID 中间件
  - [x] SubTask 4.1: 修改 `backend/app.py` 加 HTTP 中间件:
    - `request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())`
    - `request.state.request_id = request_id`(供异常处理器读取)
    - `response.headers["X-Request-ID"] = request_id`
    - 全局异常处理器 trace_id 改用 request_id
  - [x] SubTask 4.2: 验证:curl `-H "X-Request-ID: test-123-fixed" -I /api/health` 响应头 `x-request-id: test-123-fixed`;无该头时响应头含 uuid4

- [x] Task 5: Stats.total_video_seconds 真实计算
  - [x] SubTask 5.1: 修改 `backend/routers/stats.py`:
    - 模块级 `_video_seconds_cache: Optional[int] = None` + `_video_seconds_lock = asyncio.Lock()`
    - `_find_ffmpeg_binary()`: 优先 PATH, 回退 imageio-ffmpeg
    - `_probe_video_duration(ffmpeg_bin, video_path)`: subprocess.run ffmpeg -i, 正则解析 Duration
    - `_scan_total_video_seconds_sync()`: 遍历 data/media 用 ffmpeg 解析时长
    - `_get_total_video_seconds()`: asyncio.Lock + asyncio.to_thread 包裹, 双重检查缓存
    - `get_stats` 调 `_get_total_video_seconds()` 填 total_video_seconds
  - [x] SubTask 5.2: 验证:curl `/api/stats` 返回 `total_video_seconds=49375`(约 13.7 小时真实视频时长)

- [x] Task 6: migrate 事务化
  - [x] SubTask 6.1: 修改 `backend/migrate.py`:
    - `migrate_creators` 移除内部 `await db.commit()`, 注释改为"由调用者统一事务边界"
    - `sync_fts` 同样移除内部 `await db.commit()`
    - `_run` 中用 `await db.execute("BEGIN")` 包裹两个迁移函数 + `await db.execute("COMMIT")`, except 中 `ROLLBACK` + raise
  - [x] SubTask 6.2: 验证:`.venv\Scripts\python.exe -c "from backend.migrate import _run; print('OK')"` 通过

- [x] Task 7: main.py 异常保留原因
  - [x] SubTask 7.1: 修改 `main.py`:
    - `_generate_scripts_for_downloaded_videos` 的 except 改用 `utils.logger.exception(f"[Main] 视频 {aweme_dir} 转口播稿失败: {e}")`(保留 traceback)
    - `async_cleanup` 中两处 `print(...)` 改用 `utils.logger.exception(...)`, 文档注释更新
  - [x] SubTask 7.2: 验证:`.venv\Scripts\python.exe -c "import main"` 通过

- [x] Task 8: transcriber VAD/beam_size 配置化
  - [x] SubTask 8.1: 修改 `config/base_config.py` 追加:
    - `WHISPER_BEAM_SIZE = _get_int("WHISPER_BEAM_SIZE", 5)`
    - `WHISPER_VAD_FILTER = _get_bool("WHISPER_VAD_FILTER", True)`
  - [x] SubTask 8.2: 修改 `script/transcriber.py`:
    - 顶部 `import config`
    - `_do_transcribe` 中 `beam_size=config.WHISPER_BEAM_SIZE, vad_filter=config.WHISPER_VAD_FILTER`
  - [x] SubTask 8.3: 修改 `.env.example` 追加 WHISPER_BEAM_SIZE / WHISPER_VAD_FILTER 两项(含注释)
  - [x] SubTask 8.4: 验证:`.venv\Scripts\python.exe -c "from script.transcriber import transcribe; import config; print(config.WHISPER_BEAM_SIZE, config.WHISPER_VAD_FILTER)"` → `5 True`

- [x] Task 9: douyin_store.jsonl 写入加锁
  - [x] SubTask 9.1: 修改 `store/douyin_store.py`:
    - 模块级追加 `_jsonl_lock = asyncio.Lock()`
    - `_write_jsonl` 用 `async with _jsonl_lock:` 包裹 `aiofiles.open`
  - [x] SubTask 9.2: 验证:`.venv\Scripts\python.exe -c "from store.douyin_store import _write_jsonl, _jsonl_lock; print(_jsonl_lock)"` → `<asyncio.locks.Lock object at 0x... [unlocked]>`

- [x] Task 10: 全量回归 + 文档更新 + git commit
  - [x] SubTask 10.1: 后端单测:`.venv\Scripts\python.exe -m pytest tests/ -v` → 19 passed in 50.76s
  - [x] SubTask 10.2: 启动 uvicorn,curl 验证:
    - `/api/stats` → 200, total_video_seconds=49375 ✓
    - `-H "Accept-Encoding: gzip" /api/videos?page=1&page_size=20` → 200 + content-encoding: gzip ✓
    - `-H "X-Request-ID: test-123-fixed" /api/health` → 响应头 x-request-id: test-123-fixed ✓
    - `curl -I /assets/react-vendor-XXX.js` → cache-control: public, max-age=31536000, immutable ✓
    - `curl -I /` → cache-control: no-cache ✓
  - [x] SubTask 10.3: 前端构建:`npm run build` 产物 dist/assets 含 14 个 chunk,首屏 react-vendor 181KB(gzip 57KB) + index 92KB(gzip 32KB)
  - [x] SubTask 10.4: 更新 `记录.md` 追加第三批优化记录
  - [x] SubTask 10.5: git commit `perf: 第三批优化(代码分割+gzip+缓存头+请求ID+视频时长+事务+配置化)`

# Task Dependencies
- Task 1-9 互相独立,可并行
- Task 10 依赖 Task 1-9 全部完成
