# DouyinCrawler2Script 设计文档

- **文件名**: 2026-07-17-douyin-crawler-script-design.md
- **创建时间**: 2026-07-17
- **作者**: Assistant + User
- **功能描述**: 抖音视频抓取 + 视频转口播稿独立项目设计规格
- **状态**: 已批准,待实现

---

## 1. 背景与目标

### 1.1 背景
MediaCrawler 项目支持 7 个平台(抖音/小红书/快手/B站/微博/贴吧/知乎),代码耦合较重。用户希望:
1. 深入理解抖音抓取机制(已分析完成)
2. 将抖音部分抽取为独立项目
3. 新增"视频转口播稿"功能

### 1.2 目标
- 完全独立的抖音抓取项目,可单独部署、单独维护
- 保留 search / detail / creator 三种抓取模式
- 新增视频转口播稿能力(本地 faster-whisper)
- 精简依赖,移除其他平台和无用功能
- 符合用户规则:独立 .env / requirements.txt / .gitignore / 记录.md / 元信息头 / 日志

### 1.3 非目标(本期不做)
- 不做 LLM 润色整理稿、SRT 字幕、结构化总结大纲(用户仅选纯文字逐字稿)
- 不做 Web UI / API 服务
- 不保留 wordcloud、excel、csv、mongodb、postgres 存储
- 不集成其他平台

---

## 2. 用户决策记录

| 决策项 | 选择 |
|--------|------|
| 项目位置 | MediaCrawler-main 内子目录 `DouyinCrawler2Script/` |
| 项目名称 | DouyinCrawler2Script |
| 实现方案 | 方案 A:完全解耦独立项目 |
| ASR 方案 | 本地 faster-whisper |
| 口播稿形式 | 纯文字逐字稿 |
| 存储范围 | jsonl + sqlite |

---

## 3. 项目结构

```
DouyinCrawler2Script/
├── README.md                    # 项目说明
├── 记录.md                       # 工作记录(用户规则)
├── .env.example                 # 环境变量模板
├── .gitignore
├── requirements.txt             # 依赖清单(锁定版本)
├── pyproject.toml               # uv 项目配置
├── main.py                      # 主入口
├── config/
│   ├── __init__.py
│   ├── base_config.py           # 基础配置(精简版)
│   └── dy_config.py             # 抖音配置
├── crawler/                     # 抖音抓取模块(从原项目改造)
│   ├── __init__.py
│   ├── core.py                  # DouYinCrawler 主类
│   ├── client.py                # API 客户端
│   ├── login.py                 # 登录模块
│   ├── help.py                  # 签名、URL 解析
│   ├── field.py                 # 枚举
│   ├── exception.py             # 异常
│   └── models.py                # Pydantic 模型
├── store/                       # 存储模块(精简)
│   ├── __init__.py
│   ├── douyin_store.py          # jsonl + sqlite 存储
│   └── media_store.py           # 媒体文件存储
├── script/                      # 新增:视频转口播稿
│   ├── __init__.py
│   ├── audio_extractor.py       # ffmpeg 提取音频
│   ├── transcriber.py           # faster-whisper 识别
│   └── script_writer.py         # 口播稿输出
├── tools/                       # 精简版工具
│   ├── __init__.py
│   ├── utils.py
│   ├── cdp_browser.py
│   ├── httpx_util.py
│   ├── crawler_util.py
│   ├── slider_util.py
│   └── user_hash.py
├── proxy/                       # 精简版代理池
│   ├── __init__.py
│   ├── proxy_ip_pool.py
│   ├── proxy_mixin.py
│   └── providers/
│       ├── __init__.py
│       ├── jishu_http_proxy.py
│       ├── kuaidl_proxy.py
│       └── wandou_http_proxy.py
├── libs/
│   ├── douyin.js                # 签名 JS(复制)
│   └── stealth.min.js           # 反检测 JS(复制)
├── cache/                       # 精简版缓存
│   ├── __init__.py
│   └── local_cache.py
├── base/
│   ├── __init__.py
│   └── base_crawler.py          # 抽象基类
├── var.py                       # ContextVar(精简)
├── data/                        # 数据输出
│   ├── jsonl/
│   ├── sqlite/
│   ├── media/
│   └── scripts/
└── logs/                        # 日志
```

---

## 4. 核心组件设计

### 4.1 抓取模块(crawler/)

从原 `media_platform/douyin/` 改造而来:

| 文件 | 职责 | 改造点 |
|------|------|--------|
| `core.py` | DouYinCrawler 主类,三种模式调度 | 修改 import 路径,引用本项目的 store/tools |
| `client.py` | DouYinClient,API 调用 + a_bogus 签名 | 不变 |
| `login.py` | qrcode/phone/cookie 三种登录 | 不变 |
| `help.py` | a_bogus JS 签名、URL 解析 | 不变 |
| `field.py` | SearchSortType/PublishTimeType 等枚举 | 不变 |
| `exception.py` | DataFetchError | 不变 |
| `models.py` | VideoUrlInfo/CreatorUrlInfo | 不变 |

### 4.2 视频转口播稿模块(script/,新增)

#### 4.2.1 audio_extractor.py
- **入参**: `video_path: str`, `output_path: str`
- **出参**: `str`(音频文件路径)或抛异常
- **核心逻辑**: 调用 `ffmpeg-python` 将 mp4 转 wav(16kHz, mono, PCM 16-bit)
- **依赖**: 系统 ffmpeg 可执行文件

#### 4.2.2 transcriber.py
- **入参**: `audio_path: str`, `model_size: str="small"`, `language: str="zh"`, `device: str="auto"`, `compute_type: str="int8"`
- **出参**: `List[Segment]`,每个 Segment 含 `start`/`end`/`text`
- **核心逻辑**: 加载 faster-whisper 模型(单例缓存),执行 `model.transcribe()`
- **模型缓存**: 首次自动下载到 `~/.cache/huggingface/`,后续直接加载

#### 4.2.3 script_writer.py
- **入参**: `aweme_id: str`, `segments: List[Segment]`, `output_dir: str`
- **出参**: `str`(口播稿文件路径)
- **核心逻辑**: 拼接所有 segment.text 为纯文字逐字稿,写入 `data/scripts/{aweme_id}_script.txt`
- **同时**: 写入 sqlite `script` 表(aweme_id, content, create_time)

### 4.3 存储模块(store/,精简)

#### 4.3.1 douyin_store.py
- jsonl 存储: `data/jsonl/douyin_{type}_{date}.jsonl`,type ∈ {aweme, comment, creator}
- sqlite 存储: `data/sqlite/douyin.db`,三张表:
  - `aweme`: aweme_id, title, desc, creator_hash, nickname, liked_count, comment_count, share_count, video_download_url, aweme_url, create_time, last_modify_ts, source_keyword
  - `comment`: comment_id, aweme_id, content, creator_hash, nickname, like_count, parent_comment_id, create_time, last_modify_ts
  - `script`: aweme_id, content, char_count, create_time, last_modify_ts
- 工厂模式:`DouyinStoreFactory` 根据 `SAVE_DATA_OPTION` 创建 jsonl 或 sqlite 实现

#### 4.3.2 media_store.py
- 视频存储: `data/media/{aweme_id}/video.mp4`
- 图片存储: `data/media/{aweme_id}/{index:03d}.jpeg`

### 4.4 工具模块(tools/,精简)

| 文件 | 职责 |
|------|------|
| `utils.py` | logger、cookie 转换、二维码显示、format_proxy_info |
| `cdp_browser.py` | CDPBrowserManager,CDP 模式启动浏览器 |
| `httpx_util.py` | make_async_client |
| `crawler_util.py` | extract_url_params_to_dict、Slide、get_tracks |
| `slider_util.py` | 滑块验证码识别 |
| `user_hash.py` | anonymize_user_id、mask_nickname(脱敏) |

### 4.5 代理模块(proxy/,精简)

保留原项目代理池机制,供 `ENABLE_IP_PROXY=true` 时使用。三个 provider 全部保留。

### 4.6 缓存模块(cache/,精简)

只保留 `local_cache.py`(内存缓存),移除 redis。用于登录时缓存短信验证码。

---

## 5. 数据流

```
[加载 .env 配置]
        ↓
[初始化日志 + sqlite]
        ↓
[启动浏览器(Playwright + CDP)]
        ↓
[登录鉴权(qrcode/phone/cookie)]
        ↓
[选择抓取模式: search | detail | creator]
        ↓
[获取视频详情列表]
        ↓
[并发下载视频媒体 → data/media/{aweme_id}/video.mp4]
        ↓
[存储元数据 → jsonl + sqlite.aweme]
        ↓
[若 ENABLE_GET_COMMENTS: 抓取评论 → jsonl + sqlite.comment]
        ↓
[若 ENABLE_VIDEO_TO_SCRIPT:
   ├─ ffmpeg 提取音频 wav
   ├─ faster-whisper 识别 → segments
   ├─ 输出 txt 逐字稿 → data/scripts/{aweme_id}_script.txt
   └─ 写入 sqlite.script
]
        ↓
[关闭浏览器 + 数据库]
```

---

## 6. 配置设计(.env)

```env
# ========== 抓取配置 ==========
CRAWLER_TYPE=detail                    # search | detail | creator
KEYWORDS=编程副业,编程兼职              # search 模式关键词,逗号分隔
DY_SPECIFIED_ID_LIST=                  # detail 模式视频 URL/ID 列表
DY_CREATOR_ID_LIST=                    # creator 模式创作者 URL/ID 列表
LOGIN_TYPE=qrcode                      # qrcode | phone | cookie
COOKIES=                               # cookie 模式使用
HEADLESS=false
SAVE_LOGIN_STATE=true
START_PAGE=1
PUBLISH_TIME_TYPE=0

# ========== 抓取控制 ==========
CRAWLER_MAX_NOTES_COUNT=15
MAX_CONCURRENCY_NUM=1
CRAWLER_MAX_SLEEP_SEC=2
ENABLE_GET_COMMENTS=true
ENABLE_GET_SUB_COMMENTS=false
ENABLE_GET_MEIDAS=true                 # 口播稿必须开启

# ========== CDP 配置 ==========
ENABLE_CDP_MODE=true
CDP_HEADLESS=false
CDP_DEBUG_PORT=9222
CUSTOM_BROWSER_PATH=
BROWSER_LAUNCH_TIMEOUT=60
CDP_CONNECT_EXISTING=true
AUTO_CLOSE_BROWSER=true

# ========== 代理配置 ==========
ENABLE_IP_PROXY=false
IP_PROXY_POOL_COUNT=2
IP_PROXY_PROVIDER_NAME=kuaidaili       # kuaidaili | wandouhttp | static
STATIC_PROXY_URL=

# ========== 存储配置 ==========
SAVE_DATA_OPTION=jsonl                 # jsonl | sqlite
DATA_DIR=./data

# ========== 口播稿配置 ==========
ENABLE_VIDEO_TO_SCRIPT=true
WHISPER_MODEL=small                    # tiny | base | small | medium | large-v3
WHISPER_DEVICE=auto                    # auto | cpu | cuda
WHISPER_LANGUAGE=zh
WHISPER_COMPUTE_TYPE=int8              # int8 | float16 | float32

# ========== 路径配置 ==========
LOG_DIR=./logs
USER_DATA_DIR=%s_user_data_dir
```

---

## 7. 错误处理策略

| 场景 | 处理 |
|------|------|
| 单视频抓取失败 | 记录 error 日志,继续下一个,不阻塞批次 |
| 媒体下载失败 | 记录 warning,跳过该视频的口播稿生成 |
| ffmpeg 可执行缺失 | 启动时检测,若 ENABLE_VIDEO_TO_SCRIPT=true 则禁用并 warning |
| whisper 模型下载失败 | 提示手动下载或换小模型,退出 |
| 视频无音轨 | ffmpeg 输出空音频,whisper 返回空 segments,记录 info 跳过 |
| 登录超时 | 保留原 600 次重试机制 |
| a_bogus 签名失败 | 抛 DataFetchError,该视频跳过 |
| sqlite 写入失败 | 记录 error,继续(不影响 jsonl) |
| 用户中断(Ctrl+C) | main.py 注册 cleanup,关闭浏览器 + flush sqlite |

---

## 8. 测试策略

### 8.1 单元测试(tests/)
- `test_help.py`: URL 解析(各种格式)、a_bogus 签名结果非空
- `test_audio_extractor.py`: 短样本 mp4 → wav 提取成功,wav 参数正确(16kHz/mono)
- `test_transcriber.py`: 短音频识别,返回 segments 非空、text 包含中文
- `test_store.py`: jsonl 写入、sqlite 读写、script 表写入

### 8.2 集成测试
- `test_e2e_detail.py`: detail 模式抓单视频(需真实 cookie)+ 完整转口播稿流程
  - 此测试需要登录态,默认 `@pytest.mark.skip`,手动运行

### 8.3 验证标准
- 抓取模块:能成功获取至少 1 个视频详情 + 媒体下载
- 口播稿模块:能从已下载视频生成非空 txt 文件
- sqlite:三张表数据完整、可查询
- 日志:`logs/` 下有结构化日志文件

---

## 9. 依赖清单(requirements.txt)

```
# ========== 抓取 ==========
httpx==0.28.1
playwright>=1.61.0
tenacity==8.2.2
pydantic>=2.13.4
pyexecjs==1.5.1
aiofiles~=23.2.1
python-dotenv==1.0.1

# ========== 存储 ==========
aiosqlite==0.21.0

# ========== 视频转口播稿 ==========
faster-whisper>=1.0.0
ffmpeg-python>=0.2.0

# ========== 工具 ==========
pyhumps==3.8.0

# ========== 测试 ==========
pytest>=7.4.0
pytest-asyncio>=0.21.0
```

### 系统依赖
- **ffmpeg**: 系统需预装,PATH 中可访问 `ffmpeg` 命令
- **Playwright 浏览器**: 首次运行 `playwright install chromium`
- **faster-whisper 模型**: 首次运行自动下载(small 约 500MB)到 `~/.cache/huggingface/`

---

## 10. 关键改造点

1. **移除跨平台耦合**: `config/base_config.py` 只 import `dy_config`,不再 import bilibili/xhs/ks 等配置
2. **精简 var.py**: 只保留 `request_keyword_var`、`crawler_type_var`、`source_keyword_var`、`comment_tasks_var`(移除 db_conn_pool_var)
3. **精简 store**: 移除 csv/excel/mongodb/postgres 实现,只留 jsonl + sqlite + media
4. **移除 wordcloud**: 不再 import jieba/wordcloud/matplotlib,main.py 移除 wordcloud 生成逻辑
5. **新增 script 模块**: main.py 在抓取完成后,若 `ENABLE_VIDEO_TO_SCRIPT=true`,遍历 `data/media/` 下视频生成口播稿
6. **配置加载**: 从 `config.py` 模块属性改为 `.env` + `python-dotenv` 加载,支持环境变量覆盖
7. **日志**: 配置 `logging` 同时输出到控制台和 `logs/app_{date}.log` 文件
8. **元信息头**: 每个代码文件开头写明文件名、创建时间、作者、功能描述(用户规则 14)
9. **文档注释**: 每个函数和类写明入参、出参、核心逻辑(用户规则 15)

---

## 11. 范围确认

### 包含
- 抖音 search/detail/creator 三模式抓取
- jsonl + sqlite 存储
- 视频媒体下载
- 评论抓取(可选)
- 视频转口播稿(faster-whisper 纯文字逐字稿)
- CDP 模式浏览器启动
- 代理池(可选)
- 完整日志、.env、.gitignore、记录.md、requirements.txt

### 不包含
- LLM 润色稿、SRT 字幕、结构化总结
- Web UI / REST API
- 其他平台
- excel/csv/mongodb/postgres 存储
- wordcloud 词云
- 多账号轮换

---

## 12. 风险与缓解

| 风险 | 缓解 |
|------|------|
| faster-whisper 在 Windows 首次加载慢 | 文档提示,提供模型缓存路径 |
| ffmpeg 未安装 | 启动检测 + 文档说明安装方法 |
| 抖音 a_bogus 签名失效 | 保留原项目 `libs/douyin.js`,如失效需更新 JS |
| 抖音风控 | CDP 模式 + 真实浏览器 + 限速 + 代理池 |
| sqlite 并发写 | 使用 aiosqlite + 单连接,MAX_CONCURRENCY_NUM 默认 1 |

---

设计完毕。
