# 第一批优化: 安全与数据正确性 Spec

## Why
项目审计发现 11 个高优先级问题,涉及安全(CORS 路径穿越/错误泄露)、数据正确性(ON CONFLICT/save_creator/VideoCard 状态)、可用性(子进程管理/Range/WAL/ErrorBoundary)。这些问题会在真实使用中触发 bug 或留下安全隐患,需要第一批集中修复。

## What Changes

### 安全
- **CORS 收紧**: `allow_origins` 从 `["*"]` 改为显式白名单(localhost:5173 / 127.0.0.1:8000)
- **aweme_id 路径校验**: 所有接收 `aweme_id` 路径参数的路由用正则 `^\d{6,25}$` 校验,拒绝非法格式,防路径穿越
- **错误信息脱敏**: 全局异常处理器生产环境不返回 `error` 字段,仅返回 `detail` 与 `trace_id`(用请求路径 hash)

### 数据正确性
- **ON CONFLICT 全字段更新**: `douyin_store._save_aweme_to_sqlite` 的 UPDATE 分支补齐 `liked_count/collected_count/comment_count/share_count/cover_url/video_download_url/nickname` 等关键字段
- **save_creator 实现**: 从抓取结果 `author` 字段提取 `sec_uid/avatar/signature/nickname`,真正落库(不再空实现)
- **VideoCard 收藏状态同步**: 加 `useEffect` 同步外部 `video.is_favorite` prop 变化

### 子进程与可用性
- **子进程日志重定向**: `crawl_manager` 启动子进程时把 stdout/stderr 重定向到 `logs/crawl_{task_id}.log`
- **子进程超时**: 启动后用 `asyncio.create_task` 起 watcher,30 分钟超时强制 terminate
- **is_running 非阻塞**: 改为读 `returncode` 属性,不调 `await`,避免阻塞事件循环
- **进程句柄清理**: watcher 完成后 `pop` 进程句柄,避免内存增长
- **视频流 Range 支持**: `videos.stream_video` 改为手动解析 Range 头返回 206 Partial Content
- **SQLite WAL**: `db.init_db` 追加 `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL`
- **前端 ErrorBoundary**: `App.tsx` 在 `AppShell` 外包裹 `ErrorBoundary`,提供 fallback UI + 重试按钮
- **静态文件挂载顺序**: `app.py` 调整挂载顺序,`spa_fallback` 显式拦截 `/media/` 与 `/scripts/` 前缀返回 404

## Impact
- Affected specs: 无(首批优化)
- Affected code:
  - `backend/app.py`(CORS/异常/挂载顺序)
  - `backend/db.py`(WAL)
  - `backend/crawl_manager.py`(子进程管理)
  - `backend/routers/_common.py`(aweme_id 校验函数)
  - `backend/routers/videos.py`(Range / aweme_id 校验)
  - `backend/routers/export.py`(aweme_id 校验)
  - `backend/routers/categories.py`(aweme_id 校验)
  - `store/douyin_store.py`(ON CONFLICT / save_creator)
  - `frontend/src/components/VideoCard.tsx`(useEffect 同步)
  - `frontend/src/components/ErrorBoundary.tsx`(新建)
  - `frontend/src/App.tsx`(包裹 ErrorBoundary)

## ADDED Requirements

### Requirement: aweme_id 路径参数校验
系统 SHALL 对所有接收 `aweme_id` 作为路径参数的 API 路由(videos/stream/export/categories)进行格式校验,仅接受纯数字字符串(6-25 位),不符合格式的请求 SHALL 返回 400 Bad Request。

#### Scenario: 合法 aweme_id
- **WHEN** 请求 `/api/videos/7619563477673233706`
- **THEN** 正常处理,返回视频详情

#### Scenario: 非法 aweme_id(路径穿越尝试)
- **WHEN** 请求 `/api/videos/../../etc/passwd`
- **THEN** 返回 400, detail="aweme_id 格式非法"

### Requirement: 视频流支持 Range 请求
系统 SHALL 对 `/api/videos/{aweme_id}/stream` 端点支持 HTTP Range 请求,返回 206 Partial Content 与对应 Content-Range 头,使前端 `<video>` 可拖动进度条无需重新下载。

#### Scenario: 无 Range 头
- **WHEN** 请求 `GET /api/videos/{id}/stream`(无 Range 头)
- **THEN** 返回 200 + 完整文件

#### Scenario: 有 Range 头
- **WHEN** 请求 `GET /api/videos/{id}/stream` 带 `Range: bytes=0-1048575`
- **THEN** 返回 206 + `Content-Range: bytes 0-1048575/{total}` + 对应字节范围内容

### Requirement: 子进程日志落盘
系统 SHALL 将抓取子进程的 stdout/stderr 重定向到 `logs/crawl_{task_id}.log` 文件,便于排查抓取失败原因。

#### Scenario: 子进程启动
- **WHEN** 调用 `start_crawl(url)` 启动子进程
- **THEN** `logs/crawl_{task_id}.log` 文件被创建,子进程输出写入该文件

### Requirement: 子进程超时保护
系统 SHALL 对每个抓取子进程设置 30 分钟超时,超时后强制 terminate 并标记任务状态为 `failed`。

#### Scenario: 超时
- **WHEN** 子进程运行超过 30 分钟
- **THEN** 子进程被 terminate,任务 status 更新为 `failed`,error="子进程超时(30min)"

### Requirement: SQLite WAL 模式
系统 SHALL 在后端数据库连接初始化时启用 WAL 模式与 busy_timeout,避免抓取进程写与后端读的锁冲突。

#### Scenario: 并发读写
- **WHEN** 抓取子进程写入 aweme 表时后端 API 查询 videos 列表
- **THEN** 后端查询不出现 `database is locked`,正常返回结果

### Requirement: ON CONFLICT 全字段更新
系统 SHALL 在重复抓取同一视频时,用最新数据覆盖 `liked_count/collected_count/comment_count/share_count/cover_url/video_download_url/nickname` 等字段,而非仅更新 title/desc。

#### Scenario: 重复抓取
- **WHEN** 同一 aweme_id 被二次抓取,新数据 liked_count=200(旧值 100)
- **THEN** 数据库中 liked_count 更新为 200

### Requirement: save_creator 真正落库
系统 SHALL 在抓取博主时从 `author` 字段提取 `sec_uid/avatar/signature/nickname` 写入 creator 表,而非空实现。

#### Scenario: 抓取新博主
- **WHEN** 抓取一个新博主
- **THEN** creator 表新增一行,含 sec_user_id/avatar_url/signature/nickname

### Requirement: 前端全局 ErrorBoundary
系统 SHALL 在应用根组件包裹 ErrorBoundary,捕获渲染异常时显示 fallback UI(含错误简述与"重试"按钮),避免全站白屏。

#### Scenario: 渲染异常
- **WHEN** 某页面因 API 返回非预期字段渲染失败
- **THEN** 显示 fallback UI,其他导航仍可用

### Requirement: VideoCard 收藏状态同步
系统 SHALL 在 `video.is_favorite` prop 变化时同步内部 `isFav` 状态,避免父组件 invalidate 查询后显示与实际相反的星标。

#### Scenario: 父组件刷新传入新状态
- **WHEN** 父组件 invalidate 查询后传入 `video.is_favorite=true`(原 false)
- **THEN** VideoCard 星标显示为已收藏状态

### Requirement: CORS 白名单
系统 SHALL 将 CORS `allow_origins` 收紧为显式白名单 `["http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"]`,拒绝其他源。

#### Scenario: 白名单内源
- **WHEN** 来自 `http://localhost:5173` 的请求
- **THEN** 正常处理,返回 CORS 头

#### Scenario: 白名单外源
- **WHEN** 来自 `http://evil.com` 的请求
- **THEN** 不返回 `Access-Control-Allow-Origin` 头

### Requirement: 错误信息脱敏
系统 SHALL 在全局异常处理器中不返回 `error` 字段(异常字符串),仅返回 `detail="内部服务器错误"` 与 `trace_id`(请求路径+时间 hash)。

#### Scenario: 内部异常
- **WHEN** 某路由抛出未捕获异常(如 SQL 语法错误)
- **THEN** 响应 body 为 `{"detail": "内部服务器错误", "trace_id": "xxxxx"}`,不含 SQL 片段

## MODIFIED Requirements

### Requirement: 子进程管理(CrawlManager)
原有 `start_crawl` 仅 `asyncio.create_subprocess_exec` 启动子进程,无日志重定向/超时/清理。修改为:
- 启动时 stdout/stderr 重定向到 `logs/crawl_{task_id}.log`
- 启动后创建 watcher task: `await proc.wait()` + 30min 超时 + 状态同步 + 句柄清理
- `is_running()` 改为纯同步读 `returncode`,不调 await

### Requirement: 静态文件挂载顺序
原有 `/media` 与 `/scripts` 挂载在 routers 之前,`spa_fallback` 在最后。修改为:
- `spa_fallback` 显式判断 `if full_path.startswith(("media/", "scripts/", "assets/")): return 404`
- 避免不存在的静态文件路径被 SPA 回退吞掉

## REMOVED Requirements
无
