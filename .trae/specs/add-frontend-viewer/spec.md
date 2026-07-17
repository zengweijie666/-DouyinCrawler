# 抖音数据前端查看器 Spec

## Why

当前已抓取 167 个视频 + 口播稿，但只能通过文件系统目录浏览，缺少可视化检索、在线播放与口播稿同步阅读界面。需要一个本地前端查看器，支持按博主/分类浏览、视频在线播放、口播稿阅读、全文搜索，让抓取成果可被高效消费。

## What Changes

### 数据模型补全
- **新增博主表（creator）**：当前博主信息（creator_hash/nickname）冗余散落在 aweme 表，`save_creator` 为空实现。新建独立博主表，聚合博主资料与统计。
- **新增分类体系（category + aweme_category）**：抖音视频本身无分类。采用"博主维度 + 主题标签"双维度分类。
- **新增收藏表（favorite）**：标记重要视频，便于后续回看。
- **新增全文搜索索引**：基于 SQLite FTS5 对标题与口播稿建虚拟表，支持中文分词搜索。

### 后端服务
- **新增 FastAPI 后端**：异步框架，与现有 aiosqlite 兼容；提供数据查询、分类管理、文件服务（视频/封面静态托管）、搜索 API。
- **新增数据迁移脚本**：从 aweme 表聚合生成 creator 表初始数据。

### 前端应用
- **新增 React 前端**（Vite + TypeScript + Tailwind CSS + shadcn/ui）：5 个核心页面。
  - 概览页：统计仪表盘 + 最近视频
  - 博主页：博主列表 + 博主详情（含视频列表）
  - 视频库：视频卡片网格，支持分类筛选/搜索/排序
  - 视频详情：视频播放器 + 口播稿同步阅读 + 元信息 + 收藏
  - 分类管理：分类 CRUD + 视频归类

## Impact
- Affected specs: 无（首个前端 spec）
- Affected code:
  - 新增 `backend/` 目录：FastAPI 应用、路由、迁移脚本
  - 新增 `frontend/` 目录：React 应用
  - 修改 `store/sqlite_schema.py`：新增 creator/category/aweme_category/favorite/fts 表定义
  - 修改 `requirements.txt`：新增 fastapi、uvicorn、jieba（中文分词）
  - 不修改抓取流程核心逻辑（creator 表通过迁移脚本聚合，不侵入抓取代码）

## ADDED Requirements

### Requirement: 博主数据模型
系统 SHALL 提供独立的博主表，聚合博主资料与视频统计，与视频表一对多关联。

#### Scenario: 博主表结构
- **GIVEN** 抓取流程已将视频存入 aweme 表
- **WHEN** 运行迁移脚本
- **THEN** 从 aweme 表聚合生成 creator 表，包含 creator_hash(主键)、sec_user_id、nickname、avatar_url、signature、video_count、total_liked_count、first_crawl_ts、last_crawl_ts

#### Scenario: 博主列表查询
- **WHEN** 访问博主列表页
- **THEN** 返回所有博主，按视频数降序，含视频数与总点赞数

### Requirement: 分类体系
系统 SHALL 提供"博主维度 + 主题标签"双维度分类，支持手动归类与基于关键词的自动归类规则。

#### Scenario: 主题分类管理
- **WHEN** 用户在分类管理页创建分类（名称/颜色/排序）
- **THEN** 写入 category 表，可在视频库侧边栏作为筛选条件

#### Scenario: 视频归类
- **GIVEN** 一个未分类视频
- **WHEN** 用户为其指定一个或多个分类
- **THEN** 写入 aweme_category 关联表（多对多）

#### Scenario: 自动归类规则
- **WHEN** 用户为分类配置关键词规则（如"算法"→算法分类）
- **THEN** 系统根据视频标题/口播稿匹配关键词，自动建议归类，用户确认后落库

### Requirement: 视频在线播放
系统 SHALL 提供本地视频文件的在线播放能力，视频详情页内嵌 HTML5 播放器。

#### Scenario: 视频播放
- **GIVEN** 视频已下载到 data/media/{aweme_id}/video.mp4
- **WHEN** 用户打开视频详情页
- **THEN** 后端通过静态文件服务提供视频流，前端播放器支持播放/暂停/进度拖拽/倍速

### Requirement: 口播稿同步阅读
系统 SHALL 在视频详情页同步展示口播稿，支持点击文本跳转播放进度（若存在时间戳）或纯文本阅读。

#### Scenario: 口播稿展示
- **GIVEN** 视频已生成口播稿（script 表或 data/scripts/{aweme_id}_script.txt）
- **WHEN** 用户打开视频详情页
- **THEN** 右侧面板展示完整口播稿文本，支持复制全文

### Requirement: 全文搜索
系统 SHALL 提供基于标题与口播稿内容的中文全文搜索。

#### Scenario: 关键词搜索
- **WHEN** 用户在搜索框输入关键词（如"动态规划"）
- **THEN** 返回标题或口播稿含该关键词的视频列表，高亮匹配片段，按相关度排序

### Requirement: 数据概览仪表盘
系统 SHALL 在概览页展示聚合统计。

#### Scenario: 概览统计
- **WHEN** 用户访问概览页
- **THEN** 展示博主数、视频数、总口播稿字数、总视频时长、最近7天抓取数，以及最近视频列表

### Requirement: 收藏标记
系统 SHALL 允许用户标记重要视频为收藏。

#### Scenario: 收藏视频
- **GIVEN** 用户在视频详情页或视频卡片
- **WHEN** 点击收藏按钮
- **THEN** 写入 favorite 表，视频库支持"仅看收藏"筛选

### Requirement: 导出功能
系统 SHALL 支持导出口播稿与视频列表。

#### Scenario: 导出口播稿
- **WHEN** 用户在视频详情页点击"导出"
- **THEN** 下载该视频口播稿 txt 文件

#### Scenario: 导出视频清单
- **WHEN** 用户在视频库点击"导出清单"
- **THEN** 下载当前筛选结果 CSV（含标题/博主/分类/字数/链接）

## 前端设计规范

### Register 判定
这是数据浏览工具（design SERVES the product），采用 product register：克制、功能性、数据密度适中，避免装饰性元素。

### 场景句（决定主题）
用户在室内正常光线下，专注浏览抓取的抖音技术教学视频、阅读口播稿学习。文字阅读为主、视频播放为辅。→ 浅色主体（减少长文阅读眼疲劳）+ 视频播放区域深色。

### 配色策略
- 策略：Restrained（tinted neutrals + 一个强调色 ≤10%）
- 强调色：抖音红 OKLCH 近似 #FE2C55，仅用于关键操作（收藏/选中态/主按钮）
- 背景：真·近白（chroma 趋向 0，不默认暖色调）
- 文字：深灰墨色，正文 ≥4.5:1 对比度
- 表面：轻微 tinted neutral，区分卡片与背景但不堆叠嵌套卡片

### 排版
- 正文字号 16px，行高 1.6（长文口播稿阅读舒适）
- 标题层级清晰，display 标题 max ≤ 2.5rem
- 正文行宽 cap 72ch
- 中文字体：系统字体栈（PingFang SC / Microsoft YaHei / sans-serif）

### 布局
- 三栏式视频详情：左导航 / 中播放器 / 右口播稿
- 视频库：`repeat(auto-fit, minmax(280px, 1fr))` 响应式网格
- 不使用嵌套卡片；数据表格用分隔线而非边框盒

### 交互
- 视频卡片 hover 轻微上浮 + 阴影（transform，非 layout 属性）
- 筛选/搜索即时响应（debounce 300ms）
- 所有动画含 `prefers-reduced-motion` 降级

### 禁止项（impeccable absolute bans）
- 禁止侧条纹边框、渐变文字、默认玻璃态、统一卡片网格、每节小标题眉标、无意义编号眉标

## 技术栈

### 后端
- FastAPI（异步，兼容 aiosqlite）
- uvicorn（ASGI 服务器）
- jieba（中文分词，FTS5 分词器）
- 静态文件服务：FastAPI StaticFiles 托管 data/media

### 前端
- React 18 + TypeScript
- Vite（构建工具）
- Tailwind CSS（原子化样式）
- shadcn/ui（基于 Radix UI 的高质量组件）
- React Router（路由）
- TanStack Query（数据请求缓存）

### 运行
- 后端：`.venv/Scripts/python.exe -m uvicorn backend.app:app --reload --port 8000`
- 前端：`cd frontend && npm run dev`（开发）/ `npm run build`（构建到 backend 静态目录）
- 生产：FastAPI 同时托管前端构建产物 + API
