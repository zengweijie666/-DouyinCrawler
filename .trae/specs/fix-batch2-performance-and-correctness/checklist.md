# Checklist

## SQL 与交互正确性
- [x] `_build_match_expr` 对每个 token 用 `"..."` 包裹并转义内部 `"`
- [x] 搜索含引号/星号/冒号的关键词不 500
- [x] `list_videos` 的 `category_id` 参数支持 `Optional[List[int]]`
- [x] `?category_id=1&category_id=2` 返回属于分类 1 或 2 的视频
- [x] `assign_video_categories` 先 DELETE 再 INSERT(覆盖式)
- [x] 取消分类保存后,该分类关联被删除
- [x] `search.py` snippet 输出前对非 `<mark>` 段做 HTML 转义
- [x] content 含 `<script>` 时 snippet 输出为 `&lt;script&gt;`
- [x] `export_video_list` 用 StreamingResponse 流式输出
- [x] CSV 导出大数据集不 OOM(用 1 万行模拟测试或代码审查)
- [x] `auto_classify` 用 LIMIT/OFFSET 分页扫描
- [x] 大数据集自动归类不卡死

## 性能与可扩展性
- [x] `init_db` 创建 `idx_aweme_last_modify_ts` 索引
- [x] `init_db` 创建 `idx_favorite_created_ts` 索引
- [x] `PRAGMA index_list(aweme)` 含新索引
- [x] `PRAGMA index_list(favorite)` 含新索引
- [x] `jieba.initialize` 不在模块 import 时执行,改为懒加载或 lifespan 预热
- [x] uvicorn 启动不阻塞
- [x] `stream_video` 有 Range 时用 StreamingResponse 分块读取
- [x] 大 Range 请求(10MB)正常返回 206

## 前端体验
- [x] `api.ts` 显式配置 `gcTime: 5 * 60 * 1000`
- [x] 导出 `QUERY_STALE_TIME` 常量(stats/creators/categories/videoDetail)
- [x] Overview stats 查询用 `staleTime: 5min`
- [x] Creators 列表查询用 `staleTime: 5min`
- [x] Categories 列表查询用 `staleTime: 10min`
- [x] VideoDetail 查询用 `staleTime: 1min`
- [x] crawl-status 轮询 query 用 `gcTime: 30s`
- [x] `ErrorBoundary` fallback 含"返回首页"Link 按钮
- [x] `npx tsc -b` 通过
- [x] `npm run build` 产物正常

## 回归
- [x] `.venv\Scripts\python.exe -m pytest tests/ -v` 全部通过
- [x] `/api/stats` 返回 200
- [x] `/api/videos/7619563477673233706` 返回 200
- [x] `/api/search?q=华为` 返回 200 + 结果
- [x] `/api/creators` 返回 200 + 博主列表
- [x] `记录.md` 已追加第二批优化记录
- [x] git commit 完成
