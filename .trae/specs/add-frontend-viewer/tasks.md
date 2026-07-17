# Tasks

- [x] Task 1: 补全数据模型与迁移脚本
  - [x] SubTask 1.1: 修改 `store/sqlite_schema.py`,新增 creator / category / aweme_category / favorite 表 SQL,以及 title+script 的 FTS5 虚拟表与触发器
  - [x] SubTask 1.2: 创建 `backend/migrate.py`,从 aweme 表聚合生成 creator 表初始数据(video_count / total_liked_count / first/last_crawl_ts),支持幂等重跑
  - [x] SubTask 1.3: 编写 `tests/test_schema.py`,验证新表建表与迁移脚本正确性
  - [x] SubTask 1.4: 运行迁移脚本,在现有 douyin.db 上生成 creator 数据

- [x] Task 2: 搭建 FastAPI 后端骨架
  - [x] SubTask 2.1: 创建 `backend/__init__.py`、`backend/app.py`(FastAPI 实例 + CORS + 异常处理 + 生命周期)
  - [x] SubTask 2.2: 创建 `backend/db.py`,复用 aiosqlite 连接(独立于抓取进程,只读为主,写操作加锁)
  - [x] SubTask 2.3: 挂载 StaticFiles 托管 `data/media`(视频/封面)与 `data/scripts`(口播稿 txt)
  - [x] SubTask 2.4: 更新 `requirements.txt`(fastapi、uvicorn[standard]、jieba),uv 安装并验证 `uvicorn backend.app:app` 可启动
  - [x] SubTask 2.5: 创建 `backend/schemas.py`,定义 Pydantic 响应模型(Creator/Video/Category/Script/Stats)

- [x] Task 3: 实现后端 API
  - [x] SubTask 3.1: `backend/routers/creators.py` - 博主列表(分页/排序)、博主详情、博主视频列表
  - [x] SubTask 3.2: `backend/routers/videos.py` - 视频列表(分页/筛选 by 博主+分类+收藏/排序)、视频详情(含口播稿)、视频统计
  - [x] SubTask 3.3: `backend/routers/categories.py` - 分类 CRUD、视频归类(多对多)、关键词自动归类规则
  - [x] SubTask 3.4: `backend/routers/search.py` - FTS5 全文搜索(jieba 分词),返回高亮片段
  - [x] SubTask 3.5: `backend/routers/favorites.py` - 收藏/取消收藏、收藏列表
  - [x] SubTask 3.6: `backend/routers/export.py` - 导出单视频口播稿 txt、导出视频清单 CSV
  - [x] SubTask 3.7: `backend/routers/stats.py` - 概览统计(博主数/视频数/总字数/总时长/近7天抓取数)
  - [x] SubTask 3.8: 编写 `tests/test_api.py`,用 httpx AsyncClient 测试核心 API(列表/详情/搜索/分类 CRUD)

- [x] Task 4: 搭建 React 前端骨架
  - [x] SubTask 4.1: 在 `frontend/` 用 Vite 初始化 React + TypeScript 项目
  - [x] SubTask 4.2: 配置 Tailwind CSS + shadcn/ui,建立设计令牌(OKLCH 色板:近白背景/墨色文字/抖音红强调色 ≤10%)
  - [x] SubTask 4.3: 配置 React Router + TanStack Query + axios 客户端(API baseURL 指向 :8000)
  - [x] SubTask 4.4: 实现 AppShell 布局(左侧导航 + 顶部搜索栏 + 主内容区),响应式

- [x] Task 5: 实现概览页(/)
  - [x] SubTask 5.1: 统计卡片(博主数/视频数/总字数/总时长/近7天抓取数),不使用 hero-metric 模板,用横向紧凑数据条
  - [x] SubTask 5.2: 最近视频列表(横向滚动卡片,封面+标题+博主+字数)

- [x] Task 6: 实现博主列表页与详情页(/creators, /creators/:id)
  - [x] SubTask 6.1: 博主列表(响应式网格,头像+昵称+视频数+总点赞),按视频数降序
  - [x] SubTask 6.2: 博主详情页(博主信息卡 + 该博主视频列表,复用视频卡片组件)

- [x] Task 7: 实现视频库页(/videos)
  - [x] SubTask 7.1: 视频卡片网格(`repeat(auto-fit, minmax(280px, 1fr))`),封面+标题+博主+字数+收藏按钮
  - [x] SubTask 7.2: 侧边栏筛选(博主下拉 / 分类多选 / 仅看收藏 / 排序:最新/最热/字数)
  - [x] SubTask 7.3: 顶部搜索框(debounce 300ms,调 FTS5 搜索 API,结果高亮)
  - [x] SubTask 7.4: 导出清单按钮(CSV 下载)

- [x] Task 8: 实现视频详情页(/videos/:id)
  - [x] SubTask 8.1: 三栏布局:左导航 / 中 HTML5 视频播放器(支持 Range 请求流式播放) / 右口播稿面板
  - [x] SubTask 8.2: 视频元信息(标题/博主/发布时间/点赞/收藏/链接)+ 收藏按钮 + 导出口播稿按钮
  - [x] SubTask 8.3: 口播稿面板(纯文本阅读,行高 1.6,行宽 cap 72ch,复制全文按钮)
  - [x] SubTask 8.4: 关联分类显示与快速归类操作

- [x] Task 9: 实现分类管理页(/categories)
  - [x] SubTask 9.1: 分类列表(名称/颜色/视频数/排序),CRUD 操作
  - [x] SubTask 9.2: 关键词自动归类规则配置(分类+关键词列表)
  - [x] SubTask 9.3: 一键自动归类按钮(按规则匹配,展示建议列表供用户确认)

- [x] Task 10: 前后端联调与端到端验证
  - [x] SubTask 10.1: 前端构建(`npm run build`),产物由 FastAPI 通过 `_FRONTEND_DIST` 路径变量统一托管(无需复制)
  - [x] SubTask 10.2: 端到端冒烟:启动后端 → 验证根路由/API/SPA 回退/静态资源/视频流/详情/搜索 全部通过
  - [x] SubTask 10.3: 更新 `记录.md` 与 README(启动方式)

# Task Dependencies
- [Task 2] depends on [Task 1]
- [Task 3] depends on [Task 2]
- [Task 5][Task 6][Task 7][Task 8][Task 9] depend on [Task 3] and [Task 4]
- [Task 5]-[Task 9] 之间无强依赖,可并行
- [Task 10] depends on [Task 5][Task 6][Task 7][Task 8][Task 9]
