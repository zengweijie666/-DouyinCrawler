# 第二批优化: 性能与交互正确性 Spec

## Why
第一批已修复安全与数据正确性,第二批聚焦 SQL/前端交互正确性、性能与可扩展性,共 13 项中优先级问题。这些问题在大数据集或特定用户操作下会触发 bug 或性能瓶颈。

## What Changes

### SQL 与交互正确性
- **FTS5 特殊字符转义**: `search.py` `_build_match_expr` 对每个 token 用 `"..."` 包裹并转义内部 `"`,避免搜索含引号/星号/冒号时 500
- **category_id 多选支持**: `videos.py` `list_videos` 的 `category_id` 从 `Optional[int]` 改为 `Optional[List[int]] = Query(None)`,SQL 改 `IN (?, ?, ...)`,前端不用改(axios 已传数组)
- **assign_video_categories 覆盖式**: `categories.py` 改为先 `DELETE FROM aweme_category WHERE aweme_id=?` 再 INSERT 列表,使取消勾选生效
- **搜索结果 XSS 防护**: `search.py` snippet 输出前对 content 做 HTML 转义(`"`、`<`、`>`、`&`),再让 FTS5 加 `<mark>`
- **CSV 流式导出**: `export.py` `export_video_list` 改用 `StreamingResponse` + 生成器逐行 yield,避免大数据集 OOM
- **auto_classify 分页处理**: `categories.py` `auto_classify` 改为分页扫描(LIMIT/OFFSET),避免全表加载到内存

### 前端体验
- **staleTime 分级配置**: `api.ts` 全局 `staleTime: 30s` 保留,但关键查询单独配置: stats/creators 5min、categories 10min、video detail 1min
- **gcTime 显式配置**: `api.ts` 显式 `gcTime: 5 * 60 * 1000`,动态 key(crawl-status)用较短 gcTime
- **ErrorBoundary fallback 路由感知**: fallback UI 加"返回首页"按钮(Link to "/"),避免只能重试当前路由

### 性能与可扩展性
- **SQLite 索引补充**: `sqlite_schema.py` `init_db` 追加 `idx_aweme_last_modify_ts`(stats recent_7d 用)、`idx_favorite_created_ts`(favorites 列表 ORDER BY 用)
- **jieba 懒加载**: `search.py` `jieba.initialize()` 改为 `asyncio.to_thread` 在 lifespan 启动时执行,避免模块 import 时阻塞
- **视频流大文件优化**: `videos.py` `stream_video` 有 Range 时改用 `StreamingResponse` + 文件分块读取(每块 1MB),避免一次性 read 大 chunk 占内存

## Impact
- Affected specs: fix-batch1-security-and-correctness(ErrorBoundary 路由感知)
- Affected code:
  - `backend/routers/search.py`(FTS 转义 / jieba 懒加载)
  - `backend/routers/videos.py`(category_id 多选 / 流式 Range)
  - `backend/routers/categories.py`(assign 覆盖式 / auto_classify 分页)
  - `backend/routers/export.py`(CSV 流式)
  - `backend/routers/stats.py`(无需改,索引补充后自动受益)
  - `store/sqlite_schema.py`(新增 2 索引)
  - `backend/app.py`(lifespan 中 jieba 预热)
  - `frontend/src/lib/api.ts`(staleTime/gcTime)
  - `frontend/src/components/ErrorBoundary.tsx`(返回首页按钮)

## ADDED Requirements

### Requirement: FTS5 搜索特殊字符转义
系统 SHALL 对 jieba 分词后的每个 token 用双引号包裹并转义内部双引号,避免 FTS5 MATCH 语法错误。

#### Scenario: 搜索含引号
- **WHEN** 搜索 `"算法"`(含双引号)
- **THEN** 转义为 `""算法""` 包裹,正常返回结果,不 500

#### Scenario: 搜索含星号
- **WHEN** 搜索 `算法*`
- **THEN** token 包裹为 `"算法*"`,作为字面量匹配,不触发前缀通配

### Requirement: category_id 多选筛选
系统 SHALL 支持 `GET /api/videos?category_id=1&category_id=2&category_id=3` 多选筛选,SQL 用 `IN (?, ?, ?)`。

#### Scenario: 多分类筛选
- **WHEN** 请求 `?category_id=1&category_id=2`
- **THEN** 返回属于分类 1 或分类 2 的视频

### Requirement: assign_video_categories 覆盖式
系统 SHALL 在 `POST /api/videos/{id}/categories` 时先删除该视频的所有旧分类关联,再插入新列表,使取消勾选的分类生效。

#### Scenario: 取消分类
- **WHEN** 视频原属分类 [1,2,3],前端传 [1,2]
- **THEN** 数据库中分类 3 的关联被删除,只剩 [1,2]

### Requirement: 搜索结果 XSS 防护
系统 SHALL 在 FTS5 snippet 输出前对原始 content 做 HTML 转义(`"`→`&quot;` `<`→`&lt;` `>`→`&gt;` `&`→`&amp;`),再让 FTS5 注入 `<mark>` 标签。

#### Scenario: content 含 HTML
- **WHEN** 口播稿 content 含 `<script>alert(1)</script>`
- **THEN** snippet 输出为 `&lt;script&gt;alert(1)&lt;/script&gt;`,前端 dangerouslySetInnerHTML 渲染为文本,不执行脚本

### Requirement: CSV 流式导出
系统 SHALL 用 `StreamingResponse` + 生成器逐行 yield CSV 内容,避免一次性 fetchall + StringIO 导致大数据集 OOM。

#### Scenario: 大数据集导出
- **WHEN** 数据库有 1 万条视频,请求 `/api/export/video-list`
- **THEN** 响应流式输出,内存占用稳定在 MB 级,不 OOM

### Requirement: auto_classify 分页扫描
系统 SHALL 在 `POST /categories/{id}/auto-classify` 时分页扫描 aweme 表(LIMIT 500 OFFSET n),避免一次性加载全表到内存。

#### Scenario: 大数据集自动归类
- **WHEN** 数据库有 5000 条视频,触发自动归类
- **THEN** 分页扫描,每页 500 条,内存占用稳定,不卡死

### Requirement: SQLite 索引补充
系统 SHALL 在 `init_db` 中创建 `idx_aweme_last_modify_ts` 与 `idx_favorite_created_ts` 索引,加速 stats recent_7d 与 favorites 列表查询。

#### Scenario: stats recent_7d 查询
- **WHEN** 查询 `SELECT COUNT(*) FROM aweme WHERE last_modify_ts >= ?`
- **THEN** 使用 idx_aweme_last_modify_ts 索引,不全表扫描

### Requirement: jieba 懒加载
系统 SHALL 在 FastAPI lifespan 启动时用 `asyncio.to_thread(jieba.initialize)` 异步预热 jieba 词典,不在模块 import 时阻塞。

#### Scenario: 启动
- **WHEN** uvicorn 启动
- **THEN** jieba 在后台线程预热,不阻塞 lifespan 完成

### Requirement: 视频流大文件分块读取
系统 SHALL 在 `stream_video` 有 Range 请求时用 `StreamingResponse` + 1MB 分块读取,避免一次性 read 大 chunk 占内存。

#### Scenario: 大 Range 请求
- **WHEN** 请求 `Range: bytes=0-1073741823`(1GB)
- **THEN** 分块 yield 1MB,内存占用稳定,不一次性加载 1GB

### Requirement: 前端 staleTime 分级
系统 SHALL 对不同查询配置不同 staleTime: stats/creators 5min、categories 10min、video detail 1min,减少不必要的请求。

#### Scenario: 切换页面
- **WHEN** 从视频库切到概览页再切回
- **THEN** 5min 内 stats 查询不重新请求,直接用缓存

### Requirement: gcTime 显式配置
系统 SHALL 显式配置 `gcTime: 5 * 60 * 1000`,并对 `["crawl-status", taskId]` 动态 key 设较短 gcTime(30s),避免轮询切走后旧 query 长期占内存。

#### Scenario: 轮询切走
- **WHEN** 用户触发抓取后切到其他页面
- **THEN** crawl-status query 30s 后被 GC,内存释放

### Requirement: ErrorBoundary 返回首页
系统 SHALL 在 ErrorBoundary fallback UI 中加"返回首页"按钮(Link to "/"),提供除"重试"外的恢复路径。

#### Scenario: 渲染异常
- **WHEN** 某页面渲染失败显示 fallback
- **THEN** 用户可点"返回首页"跳到概览页

## MODIFIED Requirements
无

## REMOVED Requirements
无
