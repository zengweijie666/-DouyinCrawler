# Tasks

- [x] Task 1: 后端安全加固(CORS + 异常脱敏 + 静态挂载顺序)
  - [x] SubTask 1.1: 修改 `backend/app.py` CORS allow_origins 为白名单 `["http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"]`
  - [x] SubTask 1.2: 修改 `backend/app.py` 全局异常处理器:移除 `error` 字段,改返回 `trace_id`(hash(path+time))
  - [x] SubTask 1.3: 修改 `backend/app.py` `spa_fallback`:开头判断 `if full_path.startswith(("media/", "scripts/", "assets/")): return JSONResponse(404)`,避免静态路径被 SPA 吞掉
  - [x] SubTask 1.4: 验证:启动 uvicorn,curl 任意源不带 Origin 应无 CORS 头;curl `/media/nonexistent.mp4` 应返回 404 而非 HTML

- [x] Task 2: aweme_id 路径校验(防路径穿越)
  - [x] SubTask 2.1: 在 `backend/routers/_common.py` 新增 `validate_aweme_id(aweme_id: str) -> None`,用正则 `^\d{6,25}$` 校验,不符合抛 `HTTPException(400, "aweme_id 格式非法")`
  - [x] SubTask 2.2: 在以下路由函数开头调用 `validate_aweme_id`:
    - `backend/routers/videos.py` `get_video` 与 `stream_video`
    - `backend/routers/export.py` `export_script`
    - `backend/routers/categories.py` `assign_video_categories` 与 `auto_classify`(若有 aweme_id 参数)
  - [x] SubTask 2.3: 验证:curl `/api/videos/../../etc/passwd` 返回 400;curl 合法 aweme_id 正常

- [x] Task 3: 视频流 Range 请求支持
  - [x] SubTask 3.1: 修改 `backend/routers/videos.py` `stream_video`:
    - 读取 `Range` 请求头,解析 `bytes=start-end` 格式
    - 无 Range 头:返回 200 + FileResponse(完整文件)
    - 有 Range 头:打开文件 seek 到 start 读取 (end-start+1) 字节,返回 206 + `Content-Range: bytes start-end/total` + `Accept-Ranges: bytes` + `Content-Length: 读取字节数`
    - end 为空时取文件末尾
  - [x] SubTask 3.2: 用 `starlette.responses.Response` 或 `StreamingResponse` 返回字节流,media_type=`video/mp4`
  - [x] SubTask 3.3: 验证:curl `-H "Range: bytes=0-1023"` 应返回 206 + Content-Range 头;前端 `<video>` 拖动进度条无需重新下载

- [x] Task 4: SQLite WAL 模式
  - [x] SubTask 4.1: 修改 `backend/db.py` `get_db`:连接后执行 `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;`
  - [x] SubTask 4.2: 验证:`PRAGMA journal_mode` 返回 `wal`;抓取进程写入时后端查询不锁库(实际验证需抓取运行,本任务只验证 PRAGMA 生效)

- [x] Task 5: 子进程管理健壮化
  - [x] SubTask 5.1: 修改 `backend/crawl_manager.py` `start_crawl`:
    - 启动前创建日志文件 `logs/crawl_{task_id}.log`(task_id 提前生成)
    - `asyncio.create_subprocess_exec(..., stdout=log_file, stderr=STDOUT)` 重定向
    - 启动后 `asyncio.create_task(self._watcher(task_id, proc, timeout=1800))` 异步监控
  - [x] SubTask 5.2: 新增 `_watcher(task_id, proc, timeout)` 方法:
    - `try: await asyncio.wait_for(proc.wait(), timeout=timeout)`
    - 超时:`proc.terminate(); await asyncio.sleep(1); if proc.returncode is None: proc.kill()`,状态改 `failed`,error="子进程超时(30min)"
    - 正常结束:同步状态(done/failed)并 `_save_tasks()`
    - finally:`self._processes.pop(task_id, None)` 清理句柄
  - [x] SubTask 5.3: `is_running` 改为纯同步(已是同步,确认不调 await),仅读 `returncode is None`
  - [x] SubTask 5.4: 验证:启动一个抓取任务,查看 `logs/crawl_{task_id}.log` 有子进程输出;任务结束后 `_processes` 字典为空

- [x] Task 6: ON CONFLICT 全字段更新
  - [x] SubTask 6.1: 修改 `store/douyin_store.py` `_save_aweme_to_sqlite` 的 `ON CONFLICT(aweme_id) DO UPDATE SET` 分支,补齐字段:
    `title, desc, create_time, creator_hash, nickname, liked_count, collected_count, comment_count, share_count, last_modify_ts, aweme_url, cover_url, video_download_url, music_download_url, note_download_url, source_keyword`
  - [x] SubTask 6.2: 验证:用临时 db 插入一条 aweme,再插入同 aweme_id 但 liked_count 不同,确认 liked_count 被更新

- [x] Task 7: save_creator 真正落库
  - [x] SubTask 7.1: 修改 `store/douyin_store.py` `save_creator`:
    - 从 `content_item`(抓取结果)提取 `author.sec_uid`/`author.avatar_thumb.url`/`author.signature`/`author.nickname`
    - `INSERT INTO creator (creator_hash, sec_user_id, nickname, avatar_url, signature, video_count, total_liked_count, first_crawl_ts, last_crawl_ts) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(creator_hash) DO UPDATE SET sec_user_id=excluded.sec_user_id, nickname=excluded.nickname, avatar_url=excluded.avatar_url, signature=excluded.signature, last_crawl_ts=excluded.last_crawl_ts`
    - video_count/total_liked_count 仍由 migrate 聚合(抓取时无法准确知道)
  - [x] SubTask 7.2: 在抓取流程中找到调用 save_creator 的位置(若有),确保传入 author 字段;若当前未调用,则在 `_save_aweme_to_sqlite` 后追加调用
  - [x] SubTask 7.3: 验证:跑一次 migrate 后 creator 表的 sec_user_id/avatar_url/signature 不再为空(用真实抓取数据验证;单元测试用 mock)

- [x] Task 8: 前端 VideoCard 收藏状态同步
  - [x] SubTask 8.1: 修改 `frontend/src/components/VideoCard.tsx`:
    - import `useEffect`
    - 加 `useEffect(() => { setIsFav(video.is_favorite) }, [video.is_favorite])`
  - [x] SubTask 8.2: 验证:`npx tsc -b` 通过;手动测试:在视频列表切换收藏,卡片星标状态与详情页一致

- [x] Task 9: 前端全局 ErrorBoundary
  - [x] SubTask 9.1: 创建 `frontend/src/components/ErrorBoundary.tsx`:
    - 类组件继承 React.Component,实现 `getDerivedStateFromError` 与 `componentDidCatch`
    - state: `{ hasError: boolean, error: Error | null }`
    - render:hasError 时显示 fallback UI(居中卡片:错误图标 + "页面出错了" + 错误 message + "重试"按钮 onClick 重置 state)
    - fallback 用 Tailwind 样式,遵循 impeccable 约束(无渐变文字/无玻璃态/纯色卡片)
  - [x] SubTask 9.2: 修改 `frontend/src/App.tsx`:在 `<BrowserRouter>` 外层包裹 `<ErrorBoundary>`
  - [x] SubTask 9.3: 验证:`npx tsc -b` + `npm run build` 通过;手动测试:在某页面抛出异常应显示 fallback UI 而非白屏

- [x] Task 10: 全量回归与端到端验证
  - [x] SubTask 10.1: 后端单测:`.venv\Scripts\python.exe -m pytest tests/ -v` 全部通过
  - [x] SubTask 10.2: 启动 uvicorn,curl 验证:
    - `/api/stats` 200
    - `/api/videos/7619563477673233706` 200
    - `/api/videos/../etc/passwd` 400
    - `/api/videos/7619563477673233706/stream` 无 Range 200
    - `/api/videos/7619563477673233706/stream` 带 Range 206 + Content-Range
    - `/media/nonexistent.mp4` 404
    - `/api/videos/7619563477673233706` 触发异常时返回 trace_id 无 error 字段(可选)
  - [x] SubTask 10.3: 前端构建:`cd frontend && npm run build`,产物正常
  - [x] SubTask 10.4: 更新 `记录.md` 追加第一批优化记录
  - [x] SubTask 10.5: git commit

# Task Dependencies
- Task 1-9 互相独立,可并行
- Task 10 依赖 Task 1-9 全部完成
