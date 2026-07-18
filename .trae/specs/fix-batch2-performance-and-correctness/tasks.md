# Tasks

- [x] Task 1: FTS5 特殊字符转义 + jieba 懒加载
  - [x] SubTask 1.1: 修改 `backend/routers/search.py` `_build_match_expr`:
    - 对每个 token 用 `"..."` 包裹
    - 内部双引号 `"` 转义为 `""`(FTS5 转义规则)
    - 空 token 跳过
  - [x] SubTask 1.2: 修改 `backend/routers/search.py` 移除模块级 `jieba.initialize()`,改为函数内首次调用时初始化(用模块级 `_jieba_initialized` bool 标志 + 线程锁保护)
  - [x] SubTask 1.3: 验证:`.venv\Scripts\python.exe -c "from backend.routers.search import _build_match_expr; print(_build_match_expr('算法'))"` 正常;启动 uvicorn 搜索含引号关键词不 500

- [x] Task 2: category_id 多选支持
  - [x] SubTask 2.1: 修改 `backend/routers/videos.py` `list_videos`:
    - 参数改为 `category_id: Optional[List[int]] = Query(None)`
    - import `List`(从 typing)
    - WHERE 构造:`if category_id: where_parts.append(f"ac.category_id IN ({','.join('?'*len(category_id))})"); params.extend(category_id)`(注意 JOIN aweme_category 表)
    - 同步修改 count_sql 构造逻辑
  - [x] SubTask 2.2: 修改 `backend/routers/export.py` `export_video_list` 的 `_build_where`(如有独立实现)同步支持多选
  - [x] SubTask 2.3: 验证:curl `?category_id=1&category_id=2` 返回属于分类 1 或 2 的视频

- [x] Task 3: assign_video_categories 覆盖式
  - [x] SubTask 3.1: 修改 `backend/routers/categories.py` `assign_video_categories`:
    - 在 INSERT 之前加 `await db.execute("DELETE FROM aweme_category WHERE aweme_id = ?", (aweme_id,))`
    - 保留 INSERT 逻辑
    - 事务保证:DELETE + INSERT 在同一 commit
  - [x] SubTask 3.2: 验证:用 pytest 或 curl 测试:先 POST [1,2,3],再 POST [1,2],确认分类 3 被删除

- [x] Task 4: 搜索结果 XSS 防护
  - [x] SubTask 4.1: 修改 `backend/routers/search.py` search 函数:
    - 在调 FTS5 snippet 之前,不能直接改 content(FTS5 内部处理)
    - 方案:snippet 输出后,对 `<mark>` 与 `</mark>` 之外的内容做 HTML 转义。实现:
      - 用正则 `re.split(r'(<mark>.*?</mark>)', snippet)` 分割
      - 对非 `<mark>` 段做 html.escape
      - 重新拼接
    - 或更简单:FTS5 snippet 本身不转义,但用 `highlight()` 替代 `snippet()`,然后前端渲染时用 DOMPurify
    - 推荐方案:后端转义,在 search.py 内加 `_escape_snippet(snippet: str) -> str` 工具函数
  - [x] SubTask 4.2: 验证:构造 content 含 `<script>` 的测试数据,搜索后 snippet 输出为 `&lt;script&gt;`

- [x] Task 5: CSV 流式导出
  - [x] SubTask 5.1: 修改 `backend/routers/export.py` `export_video_list`:
    - 改用 `StreamingResponse` 替代 `PlainTextResponse`
    - 生成器函数 `_iter_csv_rows(sql, params)`:
      - 先 yield BOM + header 行
      - 用 `await db.execute(sql, params)` + `async for row in cursor:` 逐行 yield
      - 每行用 csv.writer 写 StringIO 再 encode
    - media_type=`text/csv; charset=utf-8`
    - Content-Disposition 保留
  - [x] SubTask 5.2: 验证:curl `/api/export/video-list` 返回 200,内容与原实现一致(含 BOM + header + 数据行)

- [x] Task 6: auto_classify 分页扫描
  - [x] SubTask 6.1: 修改 `backend/routers/categories.py` `auto_classify`:
    - 用 `LIMIT 500 OFFSET ?` 分页循环
    - 累计匹配结果,直到某页返回 < 500 条停止
    - 每页处理完释放(不保留全表)
  - [x] SubTask 6.2: 验证:curl `/api/categories/{id}/auto-classify?confirm=false` 返回建议列表,大数据集不卡死(用真实数据 168 条测试)

- [x] Task 7: SQLite 索引补充
  - [x] SubTask 7.1: 修改 `store/sqlite_schema.py` `init_db`:
    - 在现有索引之后追加:
      - `CREATE INDEX IF NOT EXISTS idx_aweme_last_modify_ts ON aweme(last_modify_ts)`
      - `CREATE INDEX IF NOT EXISTS idx_favorite_created_ts ON favorite(created_ts)`
  - [x] SubTask 7.2: 验证:启动 uvicorn 触发 init_db,用 sqlite3 查 `PRAGMA index_list(aweme)` 与 `PRAGMA index_list(favorite)` 确认新索引存在

- [x] Task 8: 视频流大文件分块读取
  - [x] SubTask 8.1: 修改 `backend/routers/videos.py` `stream_video`:
    - 有 Range 时,改用 `StreamingResponse` 替代 `Response(content=...)`
    - 生成器函数 `_iter_file_range(path, start, end)`:每块 1MB yield,直到读完 chunk_size
    - 无 Range 时保持现状(完整 read 一次性返回,小文件 OK;或也改 StreamingResponse)
    - 保留 206 状态码与 Content-Range 头
  - [x] SubTask 8.2: 验证:curl `-H "Range: bytes=0-1048575"`(1MB) 返回 206 + Content-Range + 1MB 内容;curl 大 Range(如 bytes=0-10485759,10MB) 也正常

- [x] Task 9: 前端 staleTime/gcTime 分级配置
  - [x] SubTask 9.1: 修改 `frontend/src/lib/api.ts`:
    - QueryClient defaultOptions 保持 `staleTime: 30 * 1000`
    - 显式加 `gcTime: 5 * 60 * 1000`
    - 导出常量 `QUERY_STALE_TIME = { stats: 5*60*1000, creators: 5*60*1000, categories: 10*60*1000, videoDetail: 60*1000 }`
  - [x] SubTask 9.2: 修改使用这些查询的页面,在 useQuery 中传 `staleTime`:
    - `Overview.tsx` stats 查询: `staleTime: QUERY_STALE_TIME.stats`
    - `Creators.tsx` creators 列表: `staleTime: QUERY_STALE_TIME.creators`
    - `Categories.tsx` categories 列表: `staleTime: QUERY_STALE_TIME.categories`
    - `VideoDetail.tsx` video detail: `staleTime: QUERY_STALE_TIME.videoDetail`
    - `Videos.tsx` crawl-status 轮询: `gcTime: 30 * 1000`(较短)
  - [x] SubTask 9.3: 验证:`npx tsc -b` 通过

- [x] Task 10: ErrorBoundary 返回首页按钮
  - [x] SubTask 10.1: 修改 `frontend/src/components/ErrorBoundary.tsx`:
    - import `Link` from `react-router-dom`
    - 在"重试"按钮旁加"返回首页"按钮:`<Link to="/" className="...">返回首页</Link>`
    - 两个按钮水平排列,样式一致(secondary variant 用 outline 样式)
  - [x] SubTask 10.2: 验证:`npx tsc -b` + `npm run build` 通过

- [x] Task 11: 全量回归与端到端验证
  - [x] SubTask 11.1: 后端单测:`.venv\Scripts\python.exe -m pytest tests/ -v` 全部通过
  - [x] SubTask 11.2: 启动 uvicorn,curl 验证:
    - `/api/search?q="算法"`(含引号) 不 500
    - `/api/videos?category_id=1&category_id=2` 多选生效
    - `/api/export/video-list` 200 + CSV 内容
    - `/api/videos/{id}/stream` 带 Range 206 + 大 Range 正常
    - `/api/categories/{id}/auto-classify?confirm=false` 200
  - [x] SubTask 11.3: 前端构建:`cd frontend && npm run build`,产物正常
  - [x] SubTask 11.4: 更新 `记录.md` 追加第二批优化记录
  - [x] SubTask 11.5: git commit

# Task Dependencies
- Task 1-10 互相独立,可并行
- Task 11 依赖 Task 1-10 全部完成
