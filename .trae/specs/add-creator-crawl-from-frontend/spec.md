# 前端触发博主抓取 Spec

## Why
当前抓取抖音博主视频需手动编辑 `.env` 的 `DY_CREATOR_ID_LIST` 后命令行运行 `main.py`,流程割裂。用户希望在前端直接输入博主主页链接即可触发抓取,并查看已抓取视频数量,实现"查看-抓取"闭环。

## What Changes
- 新增后端路由 `POST /api/crawl/creator`:接收博主主页 URL,校验并解析 sec_user_id,以子进程方式启动 `main.py`(env 覆盖 `CRAWLER_TYPE=creator` + `DY_CREATOR_ID_LIST=<url>`),返回 task_id
- 新增后端路由 `GET /api/crawl/status/{task_id}`:返回任务状态(running/done/failed)+已抓取视频数(基线差值法:当前 aweme 总数 - 任务启动时基线)
- 新增后端路由 `GET /api/crawl/tasks`:返回近期任务列表(供前端展示历史)
- 新增后端模块 `backend/crawl_manager.py`:任务状态管理(内存字典存子进程句柄 + JSON 文件持久化元数据),状态判定通过 `process.poll()`
- 前端 `Creators.tsx` 顶部新增"添加博主"入口:输入框 + 提交按钮 + 进度展示(轮询 status,显示"抓取中… 已抓取 N 个视频")+ 完成后刷新博主列表
- 前端 `lib/types.ts` 新增 `CrawlTask` / `CrawlStatus` 类型
- 文档:`README.md` 与 `记录.md` 更新新功能说明

## Impact
- Affected specs: `add-frontend-viewer`(博主列表页新增抓取入口,不破坏现有查看功能)
- Affected code:
  - 新增 `backend/routers/crawl.py`、`backend/crawl_manager.py`
  - 修改 `backend/app.py`(注册 crawl router)
  - 修改 `frontend/src/pages/Creators.tsx`(添加博主入口 + 进度 UI)
  - 修改 `frontend/src/lib/types.ts`(新增类型)
- 不修改任何抓取核心代码(`crawler/`、`main.py`、`store/`),通过 subprocess + 环境变量复用现有抓取流程
- 不修改 `.env`,subprocess 继承当前环境变量并仅覆盖 `CRAWLER_TYPE` 与 `DY_CREATOR_ID_LIST`

## ADDED Requirements

### Requirement: 前端触发博主抓取
系统 SHALL 提供一个前端入口,允许用户输入抖音博主主页链接并触发抓取,无需手动编辑配置文件或命令行操作。

#### Scenario: 用户输入有效博主主页链接
- **WHEN** 用户在博主列表页输入形如 `https://www.douyin.com/user/MS4wLjABAAAA...` 的链接并提交
- **THEN** 后端校验 URL 格式,解析出 sec_user_id,启动抓取子进程,返回 task_id
- **AND** 前端显示"抓取中…"状态与已抓取视频数(实时更新)

#### Scenario: 用户输入无效链接
- **WHEN** 用户输入无法解析为 sec_user_id 的字符串(非 douyin.com/user/ URL 且非 MS4wLjABAAAA 开头)
- **THEN** 后端返回 400 错误,前端展示"无法解析博主链接"提示

#### Scenario: 抓取进行中
- **WHEN** 子进程运行中(poll() 返回 None)
- **THEN** `GET /api/crawl/status/{task_id}` 返回 `{status:"running", crawled_count: N}`,N 为当前 aweme 表总数减去任务启动时记录的基线
- **AND** 前端每 3 秒轮询一次,展示已抓取数量增长

#### Scenario: 抓取完成
- **WHEN** 子进程退出码为 0
- **THEN** status 返回 `{status:"done", crawled_count: N}`,前端展示"抓取完成,共 N 个视频"并刷新博主列表

#### Scenario: 抓取失败
- **WHEN** 子进程退出码非 0
- **THEN** status 返回 `{status:"failed", crawled_count: N, error: "..."}`,前端展示失败提示

#### Scenario: 首次抓取需扫码登录
- **WHEN** 抖音登录态不存在或过期
- **THEN** 子进程会弹出浏览器要求扫码登录,前端在提交时提示用户"首次抓取会弹出浏览器,请扫码登录抖音"

#### Scenario: 并发抓取限制
- **WHEN** 已有一个抓取任务运行中,用户再次提交新博主链接
- **THEN** 后端返回 409 冲突,提示"已有抓取任务运行中,请等待完成"(避免浏览器实例冲突与 SQLite 写入竞争)

### Requirement: 任务状态持久化
系统 SHALL 将任务元数据(task_id/url/sec_user_id/status/started_at/finished_at/baseline_count/pid)持久化到 `data/crawl_tasks.json`,以便 uvicorn 重启后仍可查询历史任务。

#### Scenario: uvicorn 重启后查询状态
- **WHEN** uvicorn 重启,内存中无子进程句柄,但 JSON 文件中记录任务状态为 "running"
- **THEN** `GET /api/crawl/status/{task_id}` 返回 `{status:"interrupted", crawled_count: N}`,标记任务因服务重启而中断

### Requirement: 已抓取视频数量统计
系统 SHALL 通过"基线差值法"统计本次任务已抓取的视频数量,不修改任何抓取核心代码。

#### Scenario: 统计逻辑
- **WHEN** 任务启动时记录 `baseline_count = SELECT COUNT(*) FROM aweme`
- **THEN** 查询进度时 `crawled_count = SELECT COUNT(*) FROM aweme - baseline_count`
- **AND** 此方法基于抓取逐条 commit 写入 aweme 表的特性,准确反映本次任务新增视频数

## 设计约束
- 不修改抓取核心代码(`crawler/`、`main.py`、`store/`),全部通过 subprocess + 环境变量驱动
- subprocess 工作目录设为项目根(因 `crawler/help.py` 用相对路径加载 `libs/douyin.js`)
- subprocess 环境继承 `os.environ.copy()` 后覆盖 `CRAWLER_TYPE=creator` 与 `DY_CREATOR_ID_LIST=<url>`,其余配置(登录态/CDP/WHISPER 等)沿用 `.env`
- 并发限制:同一时刻只允许 1 个抓取任务(避免浏览器实例与 SQLite 写入冲突)
- 任务状态查询不影响抓取进程(只读 SQLite + 检查 poll())
- 前端轮询频率 3 秒,抓取完成后停止轮询
- 进程句柄仅存内存(uvicorn reload/restart 后丢失,JSON 持久化保证历史可查)
