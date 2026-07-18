# DouyinCrawler2Script

抖音视频抓取 + 视频转口播稿 一体化工具。输入博主主页链接即可自动抓取全部视频,本地 faster-whisper 语音识别生成文字口播稿,自带 Web 前端查看器在线浏览、搜索、播放、阅读。

> 适合内容创作者、研究人员、知识管理者:把抖音视频变成可搜索、可阅读、可引用的文字资料库。

---

## 目录

- [功能特性](#功能特性)
- [环境准备](#环境准备)
- [快速开始(5 步)](#快速开始5-步)
- [三种抓取模式](#三种抓取模式)
- [前端查看器](#前端查看器)
- [配置项详解](#配置项详解)
- [常见问题](#常见问题)
- [项目结构](#项目结构)
- [开发模式](#开发模式)
- [测试](#测试)
- [许可](#许可)

---

## 功能特性

- **三种抓取模式**:关键词搜索 / 指定视频 URL / 指定博主主页
- **视频媒体下载**:mp4 自动下载到本地,支持图文作品
- **评论抓取**(可选):一级评论 + 子评论
- **视频转口播稿**:基于 faster-whisper 本地语音识别,生成纯文字逐字稿(简体中文)
- **CDP 反检测浏览器**:Playwright + Chrome DevTools Protocol,反爬能力强
- **Web 前端查看器**:在线播放视频、阅读口播稿、全文搜索、分类管理、收藏
- **前端触发抓取**:在浏览器输入博主链接即可抓取,实时显示已抓取视频数
- **数据存储**:JSONL + SQLite(含 FTS5 全文索引)
- **断点续跑**:口播稿生成支持断点续传,已生成的自动跳过
- **生产级性能**:GZip 压缩 / 静态资源长缓存 / 路由级代码分割(首屏 JS < 100KB gzip)
- **可观测性**:每个响应注入 `X-Request-ID` 头,异常日志含完整堆栈与请求 ID 便于排查
- **数据安全**:aweme_id 路径校验防穿越 / CORS 白名单 / 异常脱敏不泄露内部错误
- **并发安全**:SQLite WAL 模式 / jsonl 写入加锁 / migrate 事务化

---

## 环境准备

### 1. Python 3.10+

**Windows**:
1. 访问 https://www.python.org/downloads/windows/
2. 下载 Python 3.10 / 3.11 / 3.12 安装包
3. 安装时**勾选 "Add Python to PATH"**
4. 验证:`python --version`

**macOS**:
```bash
brew install python@3.11
```

**Linux**:
```bash
sudo apt update && sudo apt install python3.11 python3.11-venv
```

### 2. uv(Python 包管理器)

**Windows**:
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS / Linux**:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

验证:`uv --version`

### 3. Node.js 18+(前端查看器需要)

**Windows**:访问 https://nodejs.org/ 下载 LTS 版安装即可。

**macOS**:
```bash
brew install node
```

**Linux**:
```bash
curl -fsSL https://deb.nodesource.com/setup_lts.x | sudo -E bash -
sudo apt install nodejs
```

验证:`node --version`(应 ≥ 18)

### 4. ffmpeg(口播稿转写必须)

**Windows**:
1. 访问 https://www.gyan.dev/ffmpeg/builds/ 下载 `ffmpeg-release-essentials.zip`
2. 解压到任意目录(如 `C:\ffmpeg`)
3. 将 `C:\ffmpeg\bin` 加入系统 PATH:
   - 右键"此电脑" → 属性 → 高级系统设置 → 环境变量
   - 在"系统变量"找到 `Path` → 编辑 → 新建 → 粘贴 `C:\ffmpeg\bin` → 确定
4. **重启终端**,验证:`ffmpeg -version`

**macOS**:
```bash
brew install ffmpeg
```

**Linux**:
```bash
sudo apt install ffmpeg
```

### 5. Chrome 或 Edge 浏览器

系统已安装即可,CDP 模式会调用本地 Chrome/Edge。无需额外配置。

---

## 快速开始(5 步)

### 第 1 步:获取代码

```bash
git clone https://gitee.com/eng-weijie/douyin-crawler.git
cd douyin-crawler
```

### 第 2 步:安装 Python 依赖

```bash
# 在项目根目录执行
uv venv                                      # 创建虚拟环境(.venv/)
.venv/Scripts/python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

> macOS / Linux 用 `.venv/bin/python` 替代 `.venv/Scripts/python.exe`。

### 第 3 步:安装 Playwright 浏览器(自动反检测)

```bash
.venv/Scripts/python.exe -m playwright install chromium
```

### 第 4 步:配置抓取参数

复制示例配置:
```bash
cp .env.example .env
```

用文本编辑器打开 `.env`,修改关键项:

```ini
# 抓取模式:creator=抓取整个博主主页
CRAWLER_TYPE=creator

# 博主主页链接(从浏览器复制完整 URL)
DY_CREATOR_ID_LIST=https://www.douyin.com/user/MS4wLjABAAAAxxxxxxxxxxxxxxxx

# 口播稿转写
ENABLE_VIDEO_TO_SCRIPT=true
WHISPER_MODEL=small           # tiny=最快/粗糙  small=推荐  medium=更准/慢
```

> 抖音博主主页 URL 获取方法:在抖音网页版打开博主主页,复制浏览器地址栏的完整链接。

### 第 5 步:运行

```bash
.venv/Scripts/python.exe main.py
```

首次运行会:
1. **自动弹出 Chrome 浏览器** → 用抖音 App 扫码登录
2. 登录成功后自动开始抓取
3. 视频逐个下载到 `data/media/{aweme_id}/video.mp4`
4. 每个视频转写生成口播稿到 `data/scripts/{aweme_id}_script.txt`
5. 元数据写入 `data/sqlite/douyin.db` 与 `data/jsonl/`

抓取完成后,终端会显示统计信息。视频与口播稿均保存在 `data/` 目录下。

---

## 三种抓取模式

在 `.env` 中修改 `CRAWLER_TYPE` 选择模式:

### 模式 1:creator(抓取博主所有视频)

```ini
CRAWLER_TYPE=creator
DY_CREATOR_ID_LIST=https://www.douyin.com/user/MS4wLjABAAAAxxxxxxxx
```

也支持多个博主(逗号分隔):
```ini
DY_CREATOR_ID_LIST=https://www.douyin.com/user/MS4wLjABAAAAaaa,https://www.douyin.com/user/MS4wLjABAAAAbbb
```

### 模式 2:detail(抓取指定视频)

```ini
CRAWLER_TYPE=detail
DY_SPECIFIED_ID_LIST=https://www.douyin.com/video/7xxxxxxxx,7619563477673233706
```

支持完整视频 URL 或纯视频 ID。

### 模式 3:search(关键词搜索)

```ini
CRAWLER_TYPE=search
KEYWORDS=编程副业,Python教程
CRAWLER_MAX_NOTES_COUNT=15    # 每个关键词抓取的最大视频数
```

### 抓取数量控制

```ini
CRAWLER_MAX_NOTES_COUNT=15    # 单次抓取上限
MAX_CONCURRENCY_NUM=1         # 并发数(建议保持 1,避免风控)
CRAWLER_MAX_SLEEP_SEC=2       # 请求间隔(秒)
```

---

## 前端查看器

抓取数据后,可启动 Web 前端查看器浏览视频、阅读口播稿、搜索分类。

### 首次使用:构建前端

```bash
cd frontend
npm install              # 安装前端依赖(国内可用: npm install --registry=https://registry.npmmirror.com)
npm run build            # 构建产物到 frontend/dist/
cd ..                    # 回到项目根目录
```

### 启动查看器

```bash
.venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

浏览器访问 **http://127.0.0.1:8000** 即可使用。

### 查看器功能

- **概览页**:博主数 / 视频数 / 口播稿总字数等统计 + 最近视频
- **博主页**:博主列表 + 博主详情(含视频列表) + **添加博主抓取**(输入主页链接,实时显示已抓取视频数)
- **视频库**:卡片网格,支持按博主 / 分类 / 收藏筛选,排序,全文搜索(标题 + 口播稿)
- **视频详情**:在线播放器 + 口播稿同步阅读 + 收藏 / 导出 / 归类
- **分类管理**:分类 CRUD + 关键词自动归类规则 + 一键自动归类

### 在前端触发抓取(推荐)

1. 启动查看器后进入「博主页」
2. 在顶部输入框粘贴抖音博主主页 URL
3. 点击「开始抓取」
4. **首次会弹出浏览器扫码登录抖音**(无法避免)
5. 前端每 3 秒轮询,实时显示已抓取视频数
6. 抓取完成自动刷新博主列表

> 同一时刻仅允许 1 个抓取任务(避免浏览器实例与 SQLite 写入冲突)。

---

## 配置项详解

`.env` 文件全部配置项:

### 抓取配置

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `CRAWLER_TYPE` | `detail` | 抓取模式:`search` / `detail` / `creator` |
| `KEYWORDS` | `编程副业,编程兼职` | search 模式关键词,逗号分隔 |
| `DY_SPECIFIED_ID_LIST` | (空) | detail 模式视频 URL/ID 列表 |
| `DY_CREATOR_ID_LIST` | (空) | creator 模式博主主页 URL 列表 |
| `LOGIN_TYPE` | `qrcode` | 登录方式:`qrcode` / `phone` / `cookie` |
| `COOKIES` | (空) | cookie 模式使用 |
| `HEADLESS` | `false` | 是否无头模式(建议 false,便于扫码) |
| `SAVE_LOGIN_STATE` | `true` | 保存登录态,下次免登录 |
| `START_PAGE` | `1` | 起始页码 |
| `PUBLISH_TIME_TYPE` | `0` | 发布时间筛选:0=不限 |

### 抓取控制

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `CRAWLER_MAX_NOTES_COUNT` | `15` | 单次抓取最大视频数 |
| `MAX_CONCURRENCY_NUM` | `1` | 并发数(建议 1) |
| `CRAWLER_MAX_SLEEP_SEC` | `2` | 请求间隔秒数 |
| `ENABLE_GET_COMMENTS` | `true` | 是否抓取评论 |
| `ENABLE_GET_SUB_COMMENTS` | `false` | 是否抓取子评论 |
| `ENABLE_GET_MEIDAS` | `true` | 是否下载媒体文件(**口播稿必须开启**) |
| `CRAWLER_MAX_COMMENTS_COUNT_SINGLENOTES` | `10` | 单视频评论抓取上限 |

### CDP 配置(反检测浏览器)

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `ENABLE_CDP_MODE` | `true` | 启用 CDP 模式 |
| `CDP_HEADLESS` | `false` | CDP 无头模式 |
| `CDP_DEBUG_PORT` | `9222` | CDP 调试端口 |
| `CUSTOM_BROWSER_PATH` | (空) | 自定义浏览器路径(留空自动检测) |
| `BROWSER_LAUNCH_TIMEOUT` | `60` | 浏览器启动超时(秒) |
| `CDP_CONNECT_EXISTING` | `true` | 是否连接已存在的浏览器实例 |
| `AUTO_CLOSE_BROWSER` | `true` | 抓取完成后自动关闭浏览器 |

### 口播稿配置

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `ENABLE_VIDEO_TO_SCRIPT` | `true` | 启用视频转口播稿 |
| `WHISPER_MODEL` | `small` | 模型:`tiny`/`base`/`small`/`medium`/`large-v3` |
| `WHISPER_DEVICE` | `auto` | 设备:`auto` / `cpu` / `cuda` |
| `WHISPER_LANGUAGE` | `zh` | 语言(中文) |
| `WHISPER_COMPUTE_TYPE` | `int8` | 计算精度:`int8`(CPU 推荐)/ `float16`(GPU)/ `float32` |
| `WHISPER_BEAM_SIZE` | `5` | beam_size 越大越准但越慢(常用 1/3/5) |
| `WHISPER_VAD_FILTER` | `true` | 是否过滤静音段(减少幻觉) |

**模型选择建议**:

| 模型 | 速度 | 准确度 | 显存/内存 | 适用场景 |
|---|---|---|---|---|
| `tiny` | 最快 | 一般 | ~1GB | 快速测试 |
| `base` | 快 | 还行 | ~1GB | 大批量低配机器 |
| `small` | 中等 | **推荐** | ~2GB | 日常使用 |
| `medium` | 慢 | 更准 | ~5GB | 高质量要求 |
| `large-v3` | 最慢 | 最准 | ~10GB | 专业转写 |

### 存储配置

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `SAVE_DATA_OPTION` | `jsonl` | 存储格式:`jsonl` / `sqlite` |
| `DATA_DIR` | `./data` | 数据目录 |
| `DISABLE_SSL_VERIFY` | `false` | 是否禁用 SSL 验证 |

### 代理配置(可选)

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `ENABLE_IP_PROXY` | `false` | 启用代理池 |
| `IP_PROXY_POOL_COUNT` | `2` | 代理池数量 |
| `IP_PROXY_PROVIDER_NAME` | `kuaidaili` | 代理服务商 |
| `STATIC_PROXY_URL` | (空) | 静态代理 URL |

---

## 常见问题

### Q1:首次运行没有弹出浏览器?

- 检查是否已运行 `.venv/Scripts/python.exe -m playwright install chromium`
- 检查 `.env` 中 `CDP_CONNECT_EXISTING=false`(true 只连接不启动)
- Windows 检查 Chrome/Edge 是否已安装

### Q2:扫码登录后没反应?

- 登录成功后控制台会打印「登录成功」日志
- 如长时间无反应,检查网络代理(`.env` 的 `ENABLE_IP_PROXY`)
- 抖音可能风控,等待几分钟后重试

### Q3:口播稿转写很慢?

- CPU 转写速度约为视频时长的 0.5-1 倍(small 模型)
- 例如 5 分钟视频约需 2-3 分钟转写
- 提速方案:
  - 降低模型:`small` → `base` 或 `tiny`
  - 使用 GPU:安装 CUDA 版 PyTorch,设置 `WHISPER_DEVICE=cuda` `WHISPER_COMPUTE_TYPE=float16`
- 支持断点续跑:中断后再次运行 `main.py` 或 `run_transcribe.py` 会跳过已生成的

### Q4:口播稿质量不好?

- 技术术语可能误识别(如「张量」「NPU」)
- 升级模型:`small` → `medium`
- 检查音频质量:背景音乐多 / 噪音大会影响识别

### Q5:前端博主只显示1个?

- 抓取代码的博主入库是聚合写入,运行迁移即可修复:
  ```bash
  .venv/Scripts/python.exe -m backend.migrate
  ```

### Q6:前端切换导航栏后抓取进度消失?

- 已修复:重新进入博主页会自动检测运行中的任务并恢复进度
- 也可手动刷新浏览器

### Q7:重复抓取同一博主,前端进度显示 0?

- 这是已知现象:基线差值法在重复抓取时,已存在的视频走 UPDATE 不新增行
- 抓取实际是成功的,只是进度统计为 0
- 完成后刷新博主页即可看到视频

### Q8:单独运行口播稿转写(不重新抓取)?

```bash
.venv/Scripts/python.exe run_transcribe.py
```

此命令跳过抓取,仅对 `data/media/` 下所有未转写的视频生成口播稿。支持断点续跑。

### Q9:如何停止正在运行的抓取?

- 后端启动的抓取子进程会随 uvicorn 退出而终止
- 命令行直接 Ctrl+C 即可

### Q10:数据库在哪里?

- SQLite 数据库:`data/sqlite/douyin.db`
- JSONL 数据:`data/jsonl/douyin.jsonl`
- 可用 DB Browser for SQLite 等工具直接查看

### Q11:接口报错如何排查?

- 每个响应都带 `X-Request-ID` 头(可由客户端传入,否则后端生成 uuid4)
- 500 错误响应体含 `trace_id`,与日志中的 `request_id` 一致
- 查看 `logs/app.log`,搜索对应 `request_id` 即可定位完整堆栈

### Q12:前端加载速度优化?

- 已启用路由级 lazy import(按需加载各页面 chunk)
- `/assets/*` 静态资源长缓存 1 年(Vite hash 命名,immutable)
- 后端 GZip 压缩 > 1KB 响应
- 首屏 JS gzip 后 < 100KB

---

## 项目结构

```
DouyinCrawler2Script/
├── main.py                    # 主入口(抓取 + 转写)
├── run_transcribe.py          # 仅运行口播稿转写(跳过抓取)
├── .env.example               # 配置模板
├── requirements.txt           # Python 依赖清单
├── pyproject.toml             # 项目元数据
│
├── config/                    # 配置加载
│   ├── base_config.py         # 基础配置(env 解析)
│   └── dy_config.py           # 抖音特定配置
│
├── crawler/                   # 抖音抓取核心
│   ├── douyin/                # 抖音具体实现
│   │   ├── core.py            # 抓取主流程
│   │   ├── client.py          # API 调用
│   │   ├── login.py           # 登录逻辑
│   │   └── ...
│   ├── field/                 # 字段定义
│   └── exception.py           # 自定义异常
│
├── tools/                     # 工具模块
│   ├── utils.py               # 通用工具
│   ├── cdp_browser.py         # CDP 浏览器管理
│   ├── browser_launcher.py    # 浏览器启动器
│   └── ...
│
├── libs/                      # 抖音签名 JS
│   ├── douyin.js
│   └── stealth.min.js
│
├── proxy/                     # 代理模块
│
├── cache/                     # 缓存
│   └── local_cache.py
│
├── store/                     # 存储模块
│   ├── sqlite_schema.py       # SQLite 表结构(含 FTS5 全文索引)
│   ├── douyin_store.py        # 数据落盘
│   └── media_store.py         # 媒体文件存储
│
├── script/                    # 口播稿模块
│   ├── audio_extractor.py     # 音频提取(ffmpeg)
│   ├── transcriber.py         # 语音识别(faster-whisper)
│   └── script_writer.py       # 口播稿写入
│
├── backend/                   # FastAPI 后端
│   ├── app.py                 # FastAPI 应用入口
│   ├── db.py                  # aiosqlite 连接
│   ├── schemas.py             # Pydantic 模型
│   ├── migrate.py             # 数据迁移(博主聚合)
│   ├── crawl_manager.py       # 抓取子进程管理
│   └── routers/               # API 路由
│       ├── creators.py        # 博主 API
│       ├── videos.py          # 视频 API
│       ├── categories.py      # 分类 API
│       ├── search.py          # 全文搜索(jieba + FTS5)
│       ├── favorites.py       # 收藏 API
│       ├── stats.py           # 统计 API
│       ├── export.py          # 导出 API
│       └── crawl.py           # 抓取触发 API
│
├── frontend/                  # React 前端
│   ├── src/
│   │   ├── pages/             # 6 个页面
│   │   ├── components/        # 组件
│   │   └── lib/               # api / types / utils
│   ├── dist/                  # 构建产物(运行后生成)
│   └── package.json
│
├── tests/                     # 单元测试
│   ├── test_schema.py
│   └── test_api.py
│
├── data/                      # 数据目录(运行后生成)
│   ├── jsonl/
│   ├── sqlite/douyin.db
│   ├── media/{aweme_id}/video.mp4
│   └── scripts/{aweme_id}_script.txt
│
└── logs/                      # 日志目录
    └── app.log
```

---

## 开发模式

前后端分离开发:

```bash
# 终端 1: 启动后端(支持热重载)
.venv/Scripts/python.exe -m uvicorn backend.app:app --reload --port 8000

# 终端 2: 启动前端 dev server
cd frontend && npm run dev
# 访问 http://localhost:5173 (自动代理 /api 到 :8000)
```

前端技术栈:
- React 19 + Vite + TypeScript
- Tailwind CSS v3 + shadcn/ui
- TanStack Query v5
- OKLCH 色彩空间设计令牌

---

## 测试

```bash
.venv/Scripts/python.exe -m pytest tests/ -v
```

包含 19 个单元测试:
- 数据模型测试(新表 / 迁移 / 收藏 CRUD)
- API 测试(stats / creators / videos / detail / search / categories / favorite / filter)

---

## 许可

仅供学习研究使用,禁止商业用途。使用本工具需遵守目标平台(抖音)的使用条款与服务协议,因使用本工具产生的任何法律责任由使用者自行承担。
