# Tasks

- [x] Task 1: 后端抓取任务管理器 `backend/crawl_manager.py`
  - [x] SubTask 1.1: 创建 `backend/crawl_manager.py`,实现 `CrawlManager` 单例类
    - 内存字典 `_processes: dict[str, asyncio.subprocess.Process]` 存子进程句柄
    - 内存字典 `_tasks: dict[str, dict]` 存任务元数据(与 JSON 同步)
    - JSON 持久化路径 `data/crawl_tasks.json`,启动时加载历史任务
    - `async def start_crawl(url: str) -> dict`:校验 URL(复用 `crawler.help.parse_creator_info_from_url` 提取 sec_user_id,失败抛 ValueError)→ 记录 baseline_count(查 aweme 表 COUNT(*))→ `asyncio.create_subprocess_exec(sys.executable, "main.py", cwd=项目根, env=覆盖后的 env)` → 生成 task_id(uuid4) → 存元数据 → 持久化 JSON → 返回 task 信息
    - `async def get_status(task_id: str) -> dict`:优先用内存句柄 poll() 判定状态(running/done/failed);若内存无句柄且 JSON 记录为 running,返回 interrupted;计算 crawled_count = 当前 aweme COUNT(*) - baseline_count
    - `def list_tasks(limit=20) -> list`:返回近期任务(按 started_at 降序)
    - `def is_running() -> bool`:检查是否有任务运行中(用于并发限制)
    - 并发限制:start_crawl 前检查 is_running(),已有运行中则抛 RuntimeError
  - [x] SubTask 1.2: 文件元信息头 + 每函数文档注释(入参/出参/核心逻辑)
  - [x] SubTask 1.3: 模块级单例 `crawl_manager = CrawlManager()`

- [x] Task 2: 后端抓取路由 `backend/routers/crawl.py` + 注册
  - [x] SubTask 2.1: 创建 `backend/routers/crawl.py`
    - `POST /crawl/creator`:body `{url: str}` → 调 `crawl_manager.start_crawl(url)` → 成功返回 `{task_id, sec_user_id, status:"running", baseline_count}`,URL 解析失败返回 400,已有任务运行返回 409
    - `GET /crawl/status/{task_id}`:返回 `{task_id, status, crawled_count, sec_user_id, url, started_at, finished_at, error}`
    - `GET /crawl/tasks`:返回近期任务列表(调 list_tasks)
  - [x] SubTask 2.2: 修改 `backend/app.py`,注册 crawl router(`app.include_router(crawl.router, prefix="/api", tags=["crawl"])`)
  - [x] SubTask 2.3: 文件元信息头 + 路由函数文档注释

- [x] Task 3: 前端添加博主入口与进度 UI
  - [x] SubTask 3.1: 修改 `frontend/src/lib/types.ts`,新增 `CrawlStatus`(running/done/failed/interrupted)与 `CrawlTask` 接口(task_id/url/sec_user_id/status/crawled_count/baseline_count/started_at/finished_at/error)
  - [x] SubTask 3.2: 修改 `frontend/src/pages/Creators.tsx`
    - 顶部新增"添加博主"区:输入框(placeholder "粘贴抖音博主主页链接")+ "开始抓取"按钮 + 首次扫码登录提示文案
    - 提交逻辑:POST /api/crawl/creator,成功后启动轮询(useQuery refetchInterval=3000,enabled=task_id 存在且 status=running)
    - 进度展示:运行中显示"抓取中… 已抓取 N 个视频"+ 旋转图标;完成显示"抓取完成,共 N 个视频"+ 自动 invalidate 博主列表查询;失败显示错误信息
    - 并发冲突(409)展示"已有抓取任务运行中,请等待完成"
    - URL 校验失败(400)展示"无法解析博主链接,请检查 URL 格式"
    - 输入框基础校验:非空 + 包含 douyin.com 或以 MS4wLjABAAAA 开头(前端预校验,减少无效请求)
  - [x] SubTask 3.3: 文件元信息头(若新建组件)/ 组件文档注释

- [x] Task 4: 端到端验证与文档更新
  - [x] SubTask 4.1: 后端 import 校验 + uvicorn 启动验证 3 个新 API(POST/GET status/GET tasks)
  - [x] SubTask 4.2: 前端 `npx tsc -b` 类型检查 + `npm run build` 构建成功
  - [x] SubTask 4.3: 更新 `README.md`(查看器功能列表追加"添加博主抓取")+ `记录.md`(追加本次工作记录)
  - [x] SubTask 4.4: checklist.md 逐项验证勾选
  - [x] SubTask 4.5: git commit

# Task Dependencies
- [Task 2] depends on [Task 1]
- [Task 3] depends on [Task 2](前端需后端 API 就绪才能联调,但类型定义可并行)
- [Task 4] depends on [Task 2] and [Task 3]
