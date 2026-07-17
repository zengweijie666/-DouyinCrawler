# Checklist

## 后端 - 任务管理器
- [x] `backend/crawl_manager.py` 已创建,含文件元信息头与每函数文档注释
- [x] `CrawlManager` 单例类实现:内存字典存子进程句柄 + JSON 持久化 `data/crawl_tasks.json`
- [x] `start_crawl(url)` 能校验 URL(复用 `crawler.help.parse_creator_info_from_url`),失败抛 ValueError
- [x] `start_crawl` 记录 baseline_count(SELECT COUNT(*) FROM aweme)作为进度统计基线
- [x] `start_crawl` 用 `asyncio.create_subprocess_exec(sys.executable, "main.py", cwd=项目根, env=...)` 启动子进程
- [x] subprocess env 覆盖 `CRAWLER_TYPE=creator` 与 `DY_CREATOR_ID_LIST=<url>`,其余继承 os.environ
- [x] `get_status(task_id)` 用 returncode 判定 running/done/failed,计算 crawled_count = 当前 aweme 总数 - baseline_count
- [x] `get_status` 在内存无句柄且 JSON 记录 running 时返回 interrupted 状态
- [x] `is_running()` 实现并发限制,`start_crawl` 在已有任务运行时抛 RuntimeError
- [x] `list_tasks(limit)` 按 started_at 降序返回近期任务
- [x] sec_user_id 格式校验:必须以 "MS4wLjABAAAA" 开头(避免垃圾输入启动无效子进程)

## 后端 - 路由
- [x] `backend/routers/crawl.py` 已创建,含文件元信息头与路由函数文档注释
- [x] `POST /api/crawl/creator` 接收 `{url}`,成功返回 task_id+sec_user_id+status,URL 无效返回 400,并发冲突返回 409
- [x] `GET /api/crawl/status/{task_id}` 返回完整状态信息(status/crawled_count/error 等)
- [x] `GET /api/crawl/tasks` 返回近期任务列表
- [x] `backend/app.py` 已注册 crawl router(prefix="/api", tags=["crawl"])

## 前端
- [x] `frontend/src/lib/types.ts` 新增 `CrawlStatus` 与 `CrawlTask` 接口
- [x] `frontend/src/pages/Creators.tsx` 顶部新增"添加博主"区:输入框 + 开始抓取按钮 + 扫码登录提示
- [x] 提交后启动轮询(refetchInterval=3000,enabled=running),展示"抓取中… 已抓取 N 个视频"
- [x] 抓取完成自动 invalidate 博主列表查询并刷新
- [x] 400 错误展示"无法解析博主链接",409 错误展示"已有抓取任务运行中"
- [x] 前端预校验:非空 + 包含 douyin.com 或以 MS4wLjABAAAA 开头
- [x] `npx tsc -b` 类型检查通过
- [x] `npm run build` 构建成功

## 端到端与文档
- [x] 后端 import 校验通过,uvicorn 启动正常
- [x] 3 个新 API(POST/GET status/GET tasks)响应格式正确(400/404/空列表 验证通过)
- [x] 并发限制生效:is_running() 检查已有任务运行时抛 RuntimeError→409
- [x] README.md 查看器功能列表追加"添加博主抓取"
- [x] 记录.md 追加本次工作记录
- [x] checklist.md 逐项验证勾选
- [x] git commit 提交信息清晰(feat: 前端触发博主抓取)
