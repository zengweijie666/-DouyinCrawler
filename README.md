# DouyinCrawler2Script

抖音视频抓取 + 视频转口播稿独立项目。从 MediaCrawler 抽取抖音抓取模块,新增基于 faster-whisper 的视频转口播稿功能。

## 功能

- 抖音视频抓取(三种模式)
  - `search`: 关键词搜索抓取
  - `detail`: 指定视频 URL/ID 抓取
  - `creator`: 指定创作者主页抓取
- 视频媒体下载(mp4)
- 评论抓取(可选)
- 视频转口播稿(本地 faster-whisper,纯文字逐字稿)
- 数据存储:jsonl + sqlite
- CDP 模式浏览器启动(反检测更强)
- 代理池支持(可选)

## 环境要求

- Python >= 3.10
- ffmpeg(系统预装,需在 PATH 中)
- Chrome 或 Edge 浏览器(CDP 模式使用)

## 安装

```bash
cd DouyinCrawler2Script

# 使用 uv 创建虚拟环境
uv venv

# 安装依赖(国内镜像加速)
.venv/Scripts/python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

# 安装 Playwright 浏览器
.venv/Scripts/python.exe -m playwright install chromium
```

### ffmpeg 安装

- **Windows**: 下载 https://ffmpeg.org/download.html,解压后将 bin 目录加入 PATH
- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt install ffmpeg`

## 配置

复制 `.env.example` 为 `.env`,按需修改:

```bash
cp .env.example .env
```

关键配置项:
- `CRAWLER_TYPE`: 抓取模式(search/detail/creator)
- `DY_SPECIFIED_ID_LIST`: detail 模式视频列表(逗号分隔)
- `ENABLE_VIDEO_TO_SCRIPT`: 是否启用视频转口播稿
- `WHISPER_MODEL`: whisper 模型大小(tiny/base/small/medium/large-v3)

## 运行

```bash
.venv/Scripts/python.exe main.py
```

首次运行会:
1. 启动浏览器,扫码登录抖音
2. 按配置抓取视频
3. 下载视频到 `data/media/{aweme_id}/video.mp4`
4. 提取音频并识别,生成口播稿到 `data/scripts/{aweme_id}_script.txt`
5. 元数据写入 `data/jsonl/` 和 `data/sqlite/douyin.db`

## 数据目录结构

```
data/
├── jsonl/          # JSONL 格式元数据
├── sqlite/         # SQLite 数据库
├── media/          # 下载的视频/图片
│   └── {aweme_id}/
│       └── video.mp4
└── scripts/        # 口播稿文本
    └── {aweme_id}_script.txt

logs/               # 运行日志
```

## 测试

```bash
.venv/Scripts/python.exe -m pytest tests/ -v
```

## 前端数据查看器

抓取数据后,可启动 Web 前端查看器浏览视频、阅读口播稿、搜索分类。

### 首次使用:构建前端

```bash
cd frontend
npm install        # 安装前端依赖
npm run build      # 构建产物到 frontend/dist/
```

### 启动查看器

```bash
# 在项目根目录执行
.venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

浏览器访问 http://127.0.0.1:8000 即可使用。

### 查看器功能

- **概览页**: 博主数/视频数/口播稿总字数等统计 + 最近视频
- **博主页**: 博主列表 + 博主详情(含视频列表) + **添加博主抓取**(输入主页链接,实时显示已抓取视频数)
- **视频库**: 卡片网格,支持按博主/分类/收藏筛选,排序,全文搜索(标题+口播稿)
- **视频详情**: 在线播放器 + 口播稿同步阅读 + 收藏/导出/归类
- **分类管理**: 分类 CRUD + 关键词自动归类规则 + 一键自动归类

> 添加博主抓取:在博主页顶部输入抖音博主主页链接并提交,后端以子进程启动抓取(首次会弹出浏览器扫码登录),前端每 3 秒轮询已抓取视频数。同一时刻仅允许 1 个抓取任务。

### 开发模式(前后端分离)

```bash
# 终端1: 启动后端
.venv/Scripts/python.exe -m uvicorn backend.app:app --reload --port 8000

# 终端2: 启动前端 dev server
cd frontend && npm run dev
# 访问 http://localhost:5173 (自动代理 /api 到 :8000)
```

## 许可

仅供学习研究使用,禁止商业用途。遵守目标平台使用条款。
