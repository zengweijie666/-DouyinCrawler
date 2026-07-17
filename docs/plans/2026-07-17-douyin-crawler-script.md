# DouyinCrawler2Script 实现计划

**Goal:** 从 MediaCrawler 抽取抖音抓取模块为独立项目,并新增视频转口播稿(faster-whisper)功能

**Architecture:** 复制抖音核心代码到独立子目录,精简依赖(移除其他平台/wordcloud/excel/csv/mongodb),store 模块重写为轻量 jsonl+aiosqlite 实现,新增 script 模块(ffmpeg+faster-whisper)。配置从 .env 加载。

**Tech Stack:** Python 3.10+ / Playwright+CDP / httpx / aiosqlite / faster-whisper / ffmpeg-python / uv

## Global Constraints

- 项目根目录: `c:\Users\24905\Desktop\Project\EfficiencyTool\MediaCrawler-main\DouyinCrawler2Script\`(下文简称 `$ROOT`)
- 源项目根目录: `c:\Users\24905\Desktop\Project\EfficiencyTool\MediaCrawler-main\`(下文简称 `$SRC`)
- Python: 用 uv 管理,虚拟环境 `.venv`,启动用 `.venv/Scripts/python.exe`
- 每个代码文件开头写元信息头(文件名/创建时间/作者/功能描述)
- 每个函数/类写文档注释(入参/出参/核心逻辑)
- 用国内镜像源安装依赖
- 测试通过后才能 commit
- 原项目 `libs/douyin.js`、`libs/stealth.min.js` 需复制
- 不修改原项目任何代码

---

## Task 1: 项目骨架与配置文件

**Files:**
- Create: `$ROOT/.gitignore`
- Create: `$ROOT/.env.example`
- Create: `$ROOT/requirements.txt`
- Create: `$ROOT/pyproject.toml`
- Create: `$ROOT/README.md`
- Create: `$ROOT/记录.md`

- [ ] **Step 1: 创建 .gitignore**

```
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
.venv/
venv/
env/
.pytest_cache/
.mypy_cache/

# uv
uv.lock

# 项目数据(不提交)
data/
logs/
browser_data/

# 环境配置
.env

# IDE
.vscode/
.idea/
*.swp
```

- [ ] **Step 2: 创建 .env.example**

完整内容见设计文档第 6 节,直接复制。

- [ ] **Step 3: 创建 requirements.txt**

```
# 抓取
httpx==0.28.1
playwright>=1.61.0
tenacity==8.2.2
pydantic>=2.13.4
pyexecjs==1.5.1
aiofiles~=23.2.1
python-dotenv==1.0.1

# 存储
aiosqlite==0.21.0

# 视频转口播稿
faster-whisper>=1.0.0
ffmpeg-python>=0.2.0

# 工具
pyhumps==3.8.0

# 测试
pytest>=7.4.0
pytest-asyncio>=0.21.0
```

- [ ] **Step 4: 创建 pyproject.toml**

```toml
[project]
name = "douyin-crawler-2-script"
version = "0.1.0"
description = "抖音视频抓取 + 视频转口播稿独立项目"
requires-python = ">=3.10"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 5: 创建 README.md**

简述项目用途、安装步骤(`uv venv && uv pip install -r requirements.txt && playwright install chromium`)、运行方式(`.venv/Scripts/python.exe main.py`)、ffmpeg 安装提示。

- [ ] **Step 6: 创建 记录.md**

```markdown
# 工作记录

## 2026-07-17
### 已完成
- 项目骨架创建(.gitignore/.env.example/requirements.txt/pyproject.toml/README.md/记录.md)

### 下一步
- 配置模块(config/)
- 基础模块(var.py/base/cache)

### 未完成
- 抓取模块改造
- 口播稿模块
```

- [ ] **Step 7: 创建数据/日志目录占位**

```bash
mkdir -p data/jsonl data/sqlite data/media data/scripts logs
```

每个目录加 `.gitkeep`。

- [ ] **Step 8: 初始化 git 并提交**

```bash
cd DouyinCrawler2Script
git init
git add .
git commit -m "feat: 初始化项目骨架"
```

---

## Task 2: 配置模块(config/)

**Files:**
- Create: `$ROOT/config/__init__.py`
- Create: `$ROOT/config/base_config.py`
- Create: `$ROOT/config/dy_config.py`

**Interfaces:**
- Produces: 全局 `config` 模块,所有模块通过 `import config` 读取配置

- [ ] **Step 1: 创建 config/__init__.py**

```python
# -*- coding: utf-8 -*-
# 文件名: __init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 配置模块入口,从 .env 加载配置并暴露为模块属性
import os
from dotenv import load_dotenv

# 加载 .env
load_dotenv()

def _get_bool(key: str, default: bool = False) -> bool:
    """从环境变量读取布尔值。"""
    val = os.getenv(key, str(default)).lower()
    return val in ("1", "true", "yes", "y", "on")

def _get_int(key: str, default: int = 0) -> int:
    """从环境变量读取整数。"""
    try:
        return int(os.getenv(key, str(default)))
    except (TypeError, ValueError):
        return default

def _get_str(key: str, default: str = "") -> str:
    """从环境变量读取字符串。"""
    return os.getenv(key, default)

def _get_list(key: str, default: list = None) -> list:
    """从环境变量读取逗号分隔列表。空则返回 default。"""
    val = os.getenv(key, "")
    if not val.strip():
        return default or []
    return [item.strip() for item in val.split(",") if item.strip()]

# 从 base_config 和 dy_config 导入所有配置项
from .base_config import *  # noqa: F401,F403
from .dy_config import *  # noqa: F401,F403
```

- [ ] **Step 2: 创建 config/base_config.py**

```python
# -*- coding: utf-8 -*-
# 文件名: base_config.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 基础配置,从环境变量加载
import os
from config import _get_bool, _get_int, _get_str

# 平台(固定抖音)
PLATFORM = "dy"

# 抓取配置
CRAWLER_TYPE = _get_str("CRAWLER_TYPE", "detail")
KEYWORDS = _get_str("KEYWORDS", "")
LOGIN_TYPE = _get_str("LOGIN_TYPE", "qrcode")
COOKIES = _get_str("COOKIES", "")
HEADLESS = _get_bool("HEADLESS", False)
SAVE_LOGIN_STATE = _get_bool("SAVE_LOGIN_STATE", True)
START_PAGE = _get_int("START_PAGE", 1)

# 抓取控制
CRAWLER_MAX_NOTES_COUNT = _get_int("CRAWLER_MAX_NOTES_COUNT", 15)
MAX_CONCURRENCY_NUM = _get_int("MAX_CONCURRENCY_NUM", 1)
CRAWLER_MAX_SLEEP_SEC = _get_int("CRAWLER_MAX_SLEEP_SEC", 2)
ENABLE_GET_COMMENTS = _get_bool("ENABLE_GET_COMMENTS", True)
ENABLE_GET_SUB_COMMENTS = _get_bool("ENABLE_GET_SUB_COMMENTS", False)
ENABLE_GET_MEIDAS = _get_bool("ENABLE_GET_MEIDAS", True)
CRAWLER_MAX_COMMENTS_COUNT_SINGLENOTES = _get_int("CRAWLER_MAX_COMMENTS_COUNT_SINGLENOTES", 10)

# CDP 配置
ENABLE_CDP_MODE = _get_bool("ENABLE_CDP_MODE", True)
CDP_HEADLESS = _get_bool("CDP_HEADLESS", False)
CDP_DEBUG_PORT = _get_int("CDP_DEBUG_PORT", 9222)
CUSTOM_BROWSER_PATH = _get_str("CUSTOM_BROWSER_PATH", "")
BROWSER_LAUNCH_TIMEOUT = _get_int("BROWSER_LAUNCH_TIMEOUT", 60)
CDP_CONNECT_EXISTING = _get_bool("CDP_CONNECT_EXISTING", True)
AUTO_CLOSE_BROWSER = _get_bool("AUTO_CLOSE_BROWSER", True)

# 代理配置
ENABLE_IP_PROXY = _get_bool("ENABLE_IP_PROXY", False)
IP_PROXY_POOL_COUNT = _get_int("IP_PROXY_POOL_COUNT", 2)
IP_PROXY_PROVIDER_NAME = _get_str("IP_PROXY_PROVIDER_NAME", "kuaidaili")
STATIC_PROXY_URL = _get_str("STATIC_PROXY_URL", "")

# 存储配置
SAVE_DATA_OPTION = _get_str("SAVE_DATA_OPTION", "jsonl")
SAVE_DATA_PATH = _get_str("DATA_DIR", "./data")
DISABLE_SSL_VERIFY = _get_bool("DISABLE_SSL_VERIFY", False)

# 缓存类型(固定内存)
CACHE_TYPE_MEMORY = "memory"

# 浏览器用户数据目录
USER_DATA_DIR = "%s_user_data_dir"

# 路径配置
LOG_DIR = _get_str("LOG_DIR", "./logs")

# 口播稿配置
ENABLE_VIDEO_TO_SCRIPT = _get_bool("ENABLE_VIDEO_TO_SCRIPT", True)
WHISPER_MODEL = _get_str("WHISPER_MODEL", "small")
WHISPER_DEVICE = _get_str("WHISPER_DEVICE", "auto")
WHISPER_LANGUAGE = _get_str("WHISPER_LANGUAGE", "zh")
WHISPER_COMPUTE_TYPE = _get_str("WHISPER_COMPUTE_TYPE", "int8")
```

- [ ] **Step 3: 创建 config/dy_config.py**

```python
# -*- coding: utf-8 -*-
# 文件名: dy_config.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音专属配置
import os
from config import _get_int, _get_list

# 发布时间过滤
PUBLISH_TIME_TYPE = _get_int("PUBLISH_TIME_TYPE", 0)

# detail 模式: 视频 URL/ID 列表
DY_SPECIFIED_ID_LIST = _get_list("DY_SPECIFIED_ID_LIST", [])

# creator 模式: 创作者 URL/ID 列表
DY_CREATOR_ID_LIST = _get_list("DY_CREATOR_ID_LIST", [])
```

> 注意: `_get_list` 读取逗号分隔。但 `.env` 中若 URL 含特殊字符需用引号。实际使用时用户可编辑 `.env`。

- [ ] **Step 4: 提交**

```bash
git add config/
git commit -m "feat: 配置模块,从 .env 加载"
```

---

## Task 3: 基础模块(var.py / base / cache)

**Files:**
- Create: `$ROOT/var.py`
- Create: `$ROOT/base/__init__.py`
- Create: `$ROOT/base/base_crawler.py`
- Create: `$ROOT/cache/__init__.py`
- Create: `$ROOT/cache/abs_cache.py`
- Create: `$ROOT/cache/local_cache.py`
- Create: `$ROOT/cache/cache_factory.py`

- [ ] **Step 1: 创建 var.py**(精简版,移除 db_conn_pool_var)

```python
# -*- coding: utf-8 -*-
# 文件名: var.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 全局 ContextVar,用于跨协程传递请求上下文
from contextvars import ContextVar
from typing import List
from asyncio.tasks import Task

request_keyword_var: ContextVar[str] = ContextVar("request_keyword", default="")
crawler_type_var: ContextVar[str] = ContextVar("crawler_type", default="")
comment_tasks_var: ContextVar[List[Task]] = ContextVar("comment_tasks", default=[])
source_keyword_var: ContextVar[str] = ContextVar("source_keyword", default="")
```

- [ ] **Step 2: 创建 base/__init__.py**(空文件加元信息头)

```python
# -*- coding: utf-8 -*-
# 文件名: base/__init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 基础抽象类包
```

- [ ] **Step 3: 创建 base/base_crawler.py**

从 `$SRC/base/base_crawler.py` 完整复制(含元信息头改造),内容不变(已是抽象基类,无平台耦合)。

- [ ] **Step 4: 创建 cache/__init__.py**(空文件加元信息头)

- [ ] **Step 5: 创建 cache/abs_cache.py**

从 `$SRC/cache/abs_cache.py` 完整复制。

- [ ] **Step 6: 创建 cache/local_cache.py**

从 `$SRC/cache/local_cache.py` 完整复制。

- [ ] **Step 7: 创建 cache/cache_factory.py**(精简,移除 redis 分支)

```python
# -*- coding: utf-8 -*-
# 文件名: cache_factory.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 缓存工厂,只支持本地内存缓存


class CacheFactory:
    """缓存工厂类"""

    @staticmethod
    def create_cache(cache_type: str, *args, **kwargs):
        """创建缓存对象。
        Args:
            cache_type: 缓存类型,仅支持 'memory'
        Returns:
            ExpiringLocalCache 实例
        """
        if cache_type == 'memory':
            from .local_cache import ExpiringLocalCache
            return ExpiringLocalCache(*args, **kwargs)
        raise ValueError(f'Unknown cache type: {cache_type}')
```

- [ ] **Step 8: 提交**

```bash
git add var.py base/ cache/
git commit -m "feat: 基础模块(var/base/cache)"
```

---

## Task 4: 工具模块(tools/utils.py 等)

**Files:**
- Create: `$ROOT/tools/__init__.py`
- Create: `$ROOT/tools/utils.py`
- Create: `$ROOT/tools/httpx_util.py`
- Create: `$ROOT/tools/crawler_util.py`
- Create: `$ROOT/tools/slider_util.py`
- Create: `$ROOT/tools/time_util.py`
- Create: `$ROOT/tools/user_hash.py`

- [ ] **Step 1: 创建 tools/__init__.py**(空文件加元信息头)

- [ ] **Step 2: 创建 tools/time_util.py**

从 `$SRC/tools/time_util.py` 完整复制。

- [ ] **Step 3: 创建 tools/crawler_util.py**

从 `$SRC/tools/crawler_util.py` 完整复制(含 `extract_url_params_to_dict`、`Slide`、`get_tracks`、`convert_browser_context_cookies`、`convert_cookies`、`convert_str_cookie_to_dict`、`find_login_qrcode`、`show_qrcode`、`format_proxy_info`)。

- [ ] **Step 4: 创建 tools/slider_util.py**

从 `$SRC/tools/slider_util.py` 完整复制。

- [ ] **Step 5: 创建 tools/user_hash.py**

从 `$SRC/tools/user_hash.py` 完整复制。

- [ ] **Step 6: 创建 tools/httpx_util.py**

从 `$SRC/tools/httpx_util.py` 完整复制(依赖 `config.DISABLE_SSL_VERIFY`,已存在)。

- [ ] **Step 7: 创建 tools/utils.py**

从 `$SRC/tools/utils.py` 完整复制,该文件仅 `from .crawler_util import *`、`from .slider_util import *`、`from .time_util import *` + `init_loging_config` + `logger` + `str2bool`。

**改造点**: 增强 `init_loging_config`,同时输出到控制台和文件。修改 `init_loging_config` 函数:

```python
def init_loging_config():
    """初始化日志,输出到控制台和文件。
    Returns:
        logging.Logger: 配置好的 logger
    """
    import logging.handlers
    import os
    import config
    level = logging.INFO
    log_dir = getattr(config, "LOG_DIR", "./logs")
    os.makedirs(log_dir, exist_ok=True)
    fmt = "%(asctime)s %(name)s %(levelname)s (%(filename)s:%(lineno)d) - %(message)s"
    datefmt = '%Y-%m-%d %H:%M:%S'
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=os.path.join(log_dir, "app.log"),
        when="midnight", backupCount=7, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(fmt, datefmt))
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(fmt, datefmt))
    logging.basicConfig(level=level, handlers=[console_handler, file_handler])
    _logger = logging.getLogger("DouyinCrawler2Script")
    _logger.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return _logger


logger = init_loging_config()
```

- [ ] **Step 8: 提交**

```bash
git add tools/
git commit -m "feat: 工具模块(tools/)"
```

---

## Task 5: libs 资源文件

**Files:**
- Copy: `$SRC/libs/douyin.js` → `$ROOT/libs/douyin.js`
- Copy: `$SRC/libs/stealth.min.js` → `$ROOT/libs/stealth.min.js`

- [ ] **Step 1: 复制 libs**

```bash
mkdir -p libs
cp "$SRC/libs/douyin.js" libs/douyin.js
cp "$SRC/libs/stealth.min.js" libs/stealth.min.js
```

- [ ] **Step 2: 提交**

```bash
git add libs/
git commit -m "feat: 复制签名与反检测 JS 资源"
```

---

## Task 6: 抓取模块(crawler/)

**Files:**
- Create: `$ROOT/crawler/__init__.py`
- Create: `$ROOT/crawler/field.py`
- Create: `$ROOT/crawler/exception.py`
- Create: `$ROOT/crawler/models.py`
- Create: `$ROOT/crawler/help.py`
- Create: `$ROOT/crawler/client.py`
- Create: `$ROOT/crawler/login.py`
- Create: `$ROOT/crawler/core.py`

- [ ] **Step 1: 创建 crawler/__init__.py**

```python
# -*- coding: utf-8 -*-
# 文件名: __init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音抓取模块包
from .core import DouYinCrawler
```

- [ ] **Step 2: 创建 crawler/field.py**

从 `$SRC/media_platform/douyin/field.py` 完整复制(改元信息头)。

- [ ] **Step 3: 创建 crawler/exception.py**

从 `$SRC/media_platform/douyin/exception.py` 完整复制(改元信息头)。

- [ ] **Step 4: 创建 crawler/models.py**

从 `$SRC/model/m_douyin.py` 完整复制(改元信息头,文件名改 `models.py`)。

- [ ] **Step 5: 创建 crawler/help.py**

从 `$SRC/media_platform/douyin/help.py` 完整复制。

**改造点**: 修改 import:
- `from model.m_douyin import VideoUrlInfo, CreatorUrlInfo` → `from .models import VideoUrlInfo, CreatorUrlInfo`

其余不变(`douyin_sign_obj = execjs.compile(open('libs/douyin.js', ...))` 路径正确)。

- [ ] **Step 6: 创建 crawler/client.py**

从 `$SRC/media_platform/douyin/client.py` 完整复制。

**改造点**: 修改 import:
- `from proxy.proxy_mixin import ProxyRefreshMixin` → `from proxy.proxy_mixin import ProxyRefreshMixin`(路径不变,本项目有 proxy 模块)

其余不变。

- [ ] **Step 7: 创建 crawler/login.py**

从 `$SRC/media_platform/douyin/login.py` 完整复制(改元信息头)。无 import 改造(引用的 config/base/tools/cache 路径均一致)。

- [ ] **Step 8: 创建 crawler/core.py**

从 `$SRC/media_platform/douyin/core.py` 完整复制(改元信息头)。

**改造点**: 修改 import:
- `from store import douyin as douyin_store` → `from store import douyin_store`
- `from .client import DouYinClient` 等相对 import 不变

其余逻辑不变。

- [ ] **Step 9: 提交**

```bash
git add crawler/
git commit -m "feat: 抖音抓取模块(crawler/)"
```

> 注意: 此时项目还无法运行(缺 store/proxy/cdp_browser),先提交保存进度。

---

## Task 7: 存储模块(store/,重写为轻量实现)

**Files:**
- Create: `$ROOT/store/__init__.py`
- Create: `$ROOT/store/douyin_store.py`
- Create: `$ROOT/store/media_store.py`
- Create: `$ROOT/store/sqlite_schema.py`

**Interfaces:**
- Produces: `store.douyin_store` 模块,提供 `update_douyin_aweme`、`batch_update_dy_aweme_comments`、`update_dy_aweme_image`、`update_dy_aweme_video`、`save_creator`、`_extract_*` 函数

- [ ] **Step 1: 创建 store/__init__.py**

```python
# -*- coding: utf-8 -*-
# 文件名: __init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 存储模块包
```

- [ ] **Step 2: 创建 store/sqlite_schema.py**(建表 SQL)

```python
# -*- coding: utf-8 -*-
# 文件名: sqlite_schema.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: sqlite 建表 SQL 定义

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS aweme (
    aweme_id TEXT PRIMARY KEY,
    aweme_type TEXT,
    title TEXT,
    `desc` TEXT,
    create_time INTEGER,
    creator_hash TEXT,
    nickname TEXT,
    liked_count TEXT,
    collected_count TEXT,
    comment_count TEXT,
    share_count TEXT,
    last_modify_ts INTEGER,
    aweme_url TEXT,
    cover_url TEXT,
    video_download_url TEXT,
    music_download_url TEXT,
    note_download_url TEXT,
    source_keyword TEXT
);

CREATE TABLE IF NOT EXISTS comment (
    comment_id TEXT PRIMARY KEY,
    create_time INTEGER,
    aweme_id TEXT,
    content TEXT,
    creator_hash TEXT,
    nickname TEXT,
    sub_comment_count TEXT,
    like_count INTEGER,
    last_modify_ts INTEGER,
    parent_comment_id TEXT,
    pictures TEXT
);

CREATE TABLE IF NOT EXISTS script (
    aweme_id TEXT PRIMARY KEY,
    content TEXT,
    char_count INTEGER,
    create_time INTEGER,
    last_modify_ts INTEGER
);
"""

async def init_db(db) -> None:
    """初始化数据库表。
    Args:
        db: aiosqlite.Connection
    """
    await db.executescript(SCHEMA_SQL)
    await db.commit()
```

- [ ] **Step 3: 创建 store/douyin_store.py**(核心存储逻辑)

```python
# -*- coding: utf-8 -*-
# 文件名: douyin_store.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音数据存储(jsonl + sqlite + 媒体),轻量重写
import asyncio
import json
import os
import pathlib
from datetime import datetime
from typing import Dict, List, Optional

import aiofiles
import aiosqlite

import config
from var import source_keyword_var
from tools import utils
from tools.user_hash import anonymize_user_id, mask_nickname
from .sqlite_schema import init_db
from .media_store import DouYinImage, DouYinVideo

# sqlite 连接单例
_db_conn: Optional[aiosqlite.Connection] = None
_db_lock = asyncio.Lock()


async def get_db() -> aiosqlite.Connection:
    """获取 sqlite 连接单例。
    Returns:
        aiosqlite.Connection
    """
    global _db_conn
    if _db_conn is None:
        async with _db_lock:
            if _db_conn is None:
                db_path = os.path.join(config.SAVE_DATA_PATH, "sqlite", "douyin.db")
                pathlib.Path(os.path.dirname(db_path)).mkdir(parents=True, exist_ok=True)
                _db_conn = await aiosqlite.connect(db_path)
                await init_db(_db_conn)
    return _db_conn


async def close_db() -> None:
    """关闭 sqlite 连接。"""
    global _db_conn
    if _db_conn is not None:
        await _db_conn.commit()
        await _db_conn.close()
        _db_conn = None


def _jsonl_path(item_type: str) -> str:
    """获取 jsonl 文件路径。
    Args:
        item_type: contents | comments | creators
    Returns:
        文件路径字符串
    """
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(config.SAVE_DATA_PATH, "jsonl", f"douyin_{item_type}_{date_str}.jsonl")
    pathlib.Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
    return path


async def _write_jsonl(item: Dict, item_type: str) -> None:
    """追加写入 jsonl。
    Args:
        item: 数据字典
        item_type: contents | comments | creators
    """
    path = _jsonl_path(item_type)
    async with aiofiles.open(path, "a", encoding="utf-8") as f:
        await f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _extract_note_image_list(aweme_detail: Dict) -> List[str]:
    """提取图文作品的图片 URL 列表。
    Args:
        aweme_detail: 抖音作品详情
    Returns:
        图片 URL 列表
    """
    images_res: List[str] = []
    images: List[Dict] = aweme_detail.get("images", [])
    if not images:
        return []
    for image in images:
        image_url_list = image.get("url_list", [])
        if image_url_list:
            images_res.append(image_url_list[-1])
    return images_res


def _extract_comment_image_list(comment_item: Dict) -> List[str]:
    """提取评论图片 URL 列表。"""
    images_res: List[str] = []
    image_list: List[Dict] = comment_item.get("image_list", [])
    if not image_list:
        return []
    for image in image_list:
        image_url_list = image.get("origin_url", {}).get("url_list", [])
        if image_url_list and len(image_url_list) > 1:
            images_res.append(image_url_list[1])
    return images_res


def _extract_content_cover_url(aweme_detail: Dict) -> str:
    """提取视频封面 URL。"""
    res_cover_url = ""
    video_item = aweme_detail.get("video", {})
    raw_cover_url_list = (video_item.get("raw_cover", {}) or video_item.get("origin_cover", {})).get("url_list", [])
    if raw_cover_url_list and len(raw_cover_url_list) > 1:
        res_cover_url = raw_cover_url_list[1]
    return res_cover_url


def _extract_video_download_url(aweme_detail: Dict) -> str:
    """提取视频下载 URL。"""
    video_item = aweme_detail.get("video", {})
    url_h264_list = video_item.get("play_addr_h264", {}).get("url_list", [])
    url_256_list = video_item.get("play_addr_256", {}).get("url_list", [])
    url_list = video_item.get("play_addr", {}).get("url_list", [])
    actual_url_list = url_h264_list or url_256_list or url_list
    if not actual_url_list or len(actual_url_list) < 2:
        return ""
    return actual_url_list[-1]


def _extract_music_download_url(aweme_detail: Dict) -> str:
    """提取音乐下载 URL。"""
    music_item = aweme_detail.get("music", {})
    play_url = music_item.get("play_url", {})
    return play_url.get("uri", "")


async def _save_aweme_to_sqlite(content_item: Dict) -> None:
    """保存作品到 sqlite(存在则更新)。"""
    db = await get_db()
    aweme_id = content_item.get("aweme_id")
    await db.execute(
        """INSERT INTO aweme (aweme_id, aweme_type, title, `desc`, create_time, creator_hash,
           nickname, liked_count, collected_count, comment_count, share_count, last_modify_ts,
           aweme_url, cover_url, video_download_url, music_download_url, note_download_url, source_keyword)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(aweme_id) DO UPDATE SET
           title=excluded.title, `desc`=excluded.`desc`, last_modify_ts=excluded.last_modify_ts""",
        (
            aweme_id, content_item.get("aweme_type"), content_item.get("title"),
            content_item.get("desc"), content_item.get("create_time"),
            content_item.get("creator_hash"), content_item.get("nickname"),
            content_item.get("liked_count"), content_item.get("collected_count"),
            content_item.get("comment_count"), content_item.get("share_count"),
            content_item.get("last_modify_ts"), content_item.get("aweme_url"),
            content_item.get("cover_url"), content_item.get("video_download_url"),
            content_item.get("music_download_url"), content_item.get("note_download_url"),
            content_item.get("source_keyword")
        )
    )
    await db.commit()


async def _save_comment_to_sqlite(comment_item: Dict) -> None:
    """保存评论到 sqlite。"""
    db = await get_db()
    comment_id = comment_item.get("comment_id")
    await db.execute(
        """INSERT INTO comment (comment_id, create_time, aweme_id, content, creator_hash,
           nickname, sub_comment_count, like_count, last_modify_ts, parent_comment_id, pictures)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(comment_id) DO UPDATE SET
           content=excluded.content, last_modify_ts=excluded.last_modify_ts""",
        (
            comment_id, comment_item.get("create_time"), comment_item.get("aweme_id"),
            comment_item.get("content"), comment_item.get("creator_hash"),
            comment_item.get("nickname"), comment_item.get("sub_comment_count"),
            comment_item.get("like_count"), comment_item.get("last_modify_ts"),
            comment_item.get("parent_comment_id"), comment_item.get("pictures")
        )
    )
    await db.commit()


async def save_script_to_sqlite(aweme_id: str, content: str) -> None:
    """保存口播稿到 sqlite。
    Args:
        aweme_id: 抖音视频 ID
        content: 口播稿文本
    """
    import time
    db = await get_db()
    now = int(time.time())
    await db.execute(
        """INSERT INTO script (aweme_id, content, char_count, create_time, last_modify_ts)
           VALUES (?,?,?,?,?)
           ON CONFLICT(aweme_id) DO UPDATE SET
           content=excluded.content, char_count=excluded.char_count, last_modify_ts=excluded.last_modify_ts""",
        (aweme_id, content, len(content), now, now)
    )
    await db.commit()


async def update_douyin_aweme(aweme_item: Dict) -> None:
    """保存抖音作品到 jsonl + sqlite。
    Args:
        aweme_item: 抖音作品原始详情
    """
    aweme_id = aweme_item.get("aweme_id")
    user_info = aweme_item.get("author", {})
    interact_info = aweme_item.get("statistics", {})
    save_content_item = {
        "aweme_id": aweme_id,
        "aweme_type": str(aweme_item.get("aweme_type")),
        "title": aweme_item.get("desc", ""),
        "desc": aweme_item.get("desc", ""),
        "create_time": aweme_item.get("create_time"),
        "creator_hash": anonymize_user_id(user_info.get("uid")),
        "nickname": mask_nickname(user_info.get("nickname")),
        "liked_count": str(interact_info.get("digg_count")),
        "collected_count": str(interact_info.get("collect_count")),
        "comment_count": str(interact_info.get("comment_count")),
        "share_count": str(interact_info.get("share_count")),
        "last_modify_ts": utils.get_current_timestamp(),
        "aweme_url": f"https://www.douyin.com/video/{aweme_id}",
        "cover_url": _extract_content_cover_url(aweme_item),
        "video_download_url": _extract_video_download_url(aweme_item),
        "music_download_url": _extract_music_download_url(aweme_item),
        "note_download_url": ",".join(_extract_note_image_list(aweme_item)),
        "source_keyword": source_keyword_var.get(),
    }
    utils.logger.info(f"[store.update_douyin_aweme] aweme id:{aweme_id}, title:{save_content_item.get('title')}")
    await _write_jsonl(save_content_item, "contents")
    try:
        await _save_aweme_to_sqlite(save_content_item)
    except Exception as e:
        utils.logger.error(f"[store.update_douyin_aweme] sqlite 写入失败: {e}")


async def batch_update_dy_aweme_comments(aweme_id: str, comments: List[Dict]) -> None:
    """批量保存评论。"""
    if not comments:
        return
    for comment_item in comments:
        await update_dy_aweme_comment(aweme_id, comment_item)


async def update_dy_aweme_comment(aweme_id: str, comment_item: Dict) -> None:
    """保存单条评论到 jsonl + sqlite。"""
    comment_aweme_id = comment_item.get("aweme_id")
    if aweme_id != comment_aweme_id:
        utils.logger.error(f"[store.update_dy_aweme_comment] comment_aweme_id: {comment_aweme_id} != aweme_id: {aweme_id}")
        return
    user_info = comment_item.get("user", {})
    comment_id = comment_item.get("cid")
    parent_comment_id = comment_item.get("reply_id", "0")
    save_comment_item = {
        "comment_id": comment_id,
        "create_time": comment_item.get("create_time"),
        "aweme_id": aweme_id,
        "content": comment_item.get("text"),
        "creator_hash": anonymize_user_id(user_info.get("uid")),
        "nickname": mask_nickname(user_info.get("nickname")),
        "sub_comment_count": str(comment_item.get("reply_comment_total", 0)),
        "like_count": (comment_item.get("digg_count") if comment_item.get("digg_count") else 0),
        "last_modify_ts": utils.get_current_timestamp(),
        "parent_comment_id": parent_comment_id,
        "pictures": ",".join(_extract_comment_image_list(comment_item)),
    }
    utils.logger.info(f"[store.update_dy_aweme_comment] comment: {comment_id}")
    await _write_jsonl(save_comment_item, "comments")
    try:
        await _save_comment_to_sqlite(save_comment_item)
    except Exception as e:
        utils.logger.error(f"[store.update_dy_aweme_comment] sqlite 写入失败: {e}")


async def save_creator(user_id: str, creator: Dict) -> None:
    """教学版:创作者个人资料不落库。"""
    return


async def update_dy_aweme_image(aweme_id, pic_content, extension_file_name) -> None:
    """保存抖音图文作品的图片。
    Args:
        aweme_id: 抖音作品 ID
        pic_content: 图片二进制
        extension_file_name: 文件名(如 000.jpeg)
    """
    await DouYinImage().store_image({"aweme_id": aweme_id, "pic_content": pic_content, "extension_file_name": extension_file_name})


async def update_dy_aweme_video(aweme_id, video_content, extension_file_name) -> None:
    """保存抖音短视频。
    Args:
        aweme_id: 抖音作品 ID
        video_content: 视频二进制
        extension_file_name: 文件名(如 video.mp4)
    """
    await DouYinVideo().store_video({"aweme_id": aweme_id, "video_content": video_content, "extension_file_name": extension_file_name})
```

- [ ] **Step 4: 创建 store/media_store.py**(媒体存储,路径改为 data/media/{aweme_id}/)

```python
# -*- coding: utf-8 -*-
# 文件名: media_store.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音媒体(图片/视频)本地存储
import pathlib
from typing import Dict

import aiofiles

from base.base_crawler import AbstractStoreImage, AbstractStoreVideo
from tools import utils
import config


class DouYinImage(AbstractStoreImage):
    """抖音图文作品图片存储。"""

    def __init__(self):
        """初始化图片存储路径。"""
        self.image_store_path = f"{config.SAVE_DATA_PATH}/media"

    async def store_image(self, image_content_item: Dict) -> None:
        """存储图片。
        Args:
            image_content_item: 含 aweme_id/pic_content/extension_file_name
        """
        await self.save_image(
            image_content_item.get("aweme_id"),
            image_content_item.get("pic_content"),
            image_content_item.get("extension_file_name"),
        )

    async def save_image(self, aweme_id: str, pic_content: bytes, extension_file_name: str) -> None:
        """保存图片到 data/media/{aweme_id}/{extension_file_name}。"""
        save_dir = f"{self.image_store_path}/{aweme_id}"
        pathlib.Path(save_dir).mkdir(parents=True, exist_ok=True)
        save_file_name = f"{save_dir}/{extension_file_name}"
        async with aiofiles.open(save_file_name, "wb") as f:
            await f.write(pic_content)
        utils.logger.info(f"[DouYinImage.save_image] save image {save_file_name} success")


class DouYinVideo(AbstractStoreVideo):
    """抖音短视频存储。"""

    def __init__(self):
        """初始化视频存储路径。"""
        self.video_store_path = f"{config.SAVE_DATA_PATH}/media"

    async def store_video(self, video_content_item: Dict) -> None:
        """存储视频。
        Args:
            video_content_item: 含 aweme_id/video_content/extension_file_name
        """
        await self.save_video(
            video_content_item.get("aweme_id"),
            video_content_item.get("video_content"),
            video_content_item.get("extension_file_name"),
        )

    async def save_video(self, aweme_id: str, video_content: bytes, extension_file_name: str) -> None:
        """保存视频到 data/media/{aweme_id}/{extension_file_name}。"""
        save_dir = f"{self.video_store_path}/{aweme_id}"
        pathlib.Path(save_dir).mkdir(parents=True, exist_ok=True)
        save_file_name = f"{save_dir}/{extension_file_name}"
        async with aiofiles.open(save_file_name, "wb") as f:
            await f.write(video_content)
        utils.logger.info(f"[DouYinVideo.save_video] save video {save_file_name} success")


def get_video_path(aweme_id: str) -> str:
    """获取已下载视频的路径。
    Args:
        aweme_id: 抖音作品 ID
    Returns:
        视频文件路径
    """
    return f"{config.SAVE_DATA_PATH}/media/{aweme_id}/video.mp4"
```

- [ ] **Step 5: 提交**

```bash
git add store/
git commit -m "feat: 存储模块(jsonl+sqlite+media,轻量重写)"
```

---

## Task 8: 代理模块(proxy/)

**Files:**
- Create: `$ROOT/proxy/__init__.py`
- Create: `$ROOT/proxy/types.py`
- Create: `$ROOT/proxy/base_proxy.py`
- Create: `$ROOT/proxy/proxy_mixin.py`
- Create: `$ROOT/proxy/proxy_ip_pool.py`
- Create: `$ROOT/proxy/providers/__init__.py`
- Create: `$ROOT/proxy/providers/jishu_http_proxy.py`
- Create: `$ROOT/proxy/providers/kuaidl_proxy.py`
- Create: `$ROOT/proxy/providers/wandou_http_proxy.py`

- [ ] **Step 1: 复制 proxy 模块**

从 `$SRC/proxy/` 完整复制所有文件到 `$ROOT/proxy/`,递归保留目录结构。仅修改各文件元信息头(作者改为 DouyinCrawler2Script)。

```bash
cp -r "$SRC/proxy/." proxy/
```

- [ ] **Step 2: 验证 import 无误**

proxy 模块依赖 `config`、`tools.utils`,本项目均已存在。无需改造。

- [ ] **Step 3: 提交**

```bash
git add proxy/
git commit -m "feat: 代理模块(proxy/)"
```

---

## Task 9: CDP 浏览器模块(tools/cdp_browser.py)

**Files:**
- Create: `$ROOT/tools/cdp_browser.py`

- [ ] **Step 1: 创建 tools/cdp_browser.py**

从 `$SRC/tools/cdp_browser.py` 完整复制(改元信息头)。依赖 `config`、`tools.utils`,均已存在。

- [ ] **Step 2: 检查依赖文件**

`cdp_browser.py` 可能依赖 `tools/app_runner.py` 或 `tools/browser_launcher.py`。读取 `$SRC/tools/cdp_browser.py` 顶部 import,若有则一并复制。

- [ ] **Step 3: 提交**

```bash
git add tools/cdp_browser.py
git commit -m "feat: CDP 浏览器模块"
```

---

## Task 10: 口播稿模块 - 音频提取(audio_extractor.py)

**Files:**
- Create: `$ROOT/script/__init__.py`
- Create: `$ROOT/script/audio_extractor.py`
- Test: `$ROOT/tests/test_audio_extractor.py`

**Interfaces:**
- Produces: `extract_audio(video_path, output_path) -> str`

- [ ] **Step 1: 写失败测试 tests/test_audio_extractor.py**

```python
# -*- coding: utf-8 -*-
# 文件名: test_audio_extractor.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 音频提取单元测试
import os
import tempfile
import pytest
import ffmpeg
import numpy as np

from script.audio_extractor import extract_audio


@pytest.fixture
def sample_video(tmp_path):
    """生成 1 秒静音测试视频。"""
    video_path = str(tmp_path / "test.mp4")
    # 用 ffmpeg 生成 1 秒静音视频(含静音音轨)
    (
        ffmpeg
        .input("lavfi", f="anullsrc=channel_layout=mono:sample_rate=16000", t=1)
        .output(video_path, vcodec="libx264", acodec="aac", f="mp4", pix_fmt="yuv420p",
                s="320x240", r=25)
        .overwrite_output()
        .run(quiet=True)
    )
    return video_path


@pytest.mark.asyncio
async def test_extract_audio_creates_wav(sample_video, tmp_path):
    """测试提取音频生成 wav 文件。"""
    output_path = str(tmp_path / "out.wav")
    result = await extract_audio(sample_video, output_path)
    assert os.path.exists(result)
    assert result.endswith(".wav")


@pytest.mark.asyncio
async def test_extract_audio_missing_ffmpeg(monkeypatch, sample_video, tmp_path):
    """测试 ffmpeg 缺失时抛异常。"""
    import script.audio_extractor as ae
    monkeypatch.setattr(ae, "_check_ffmpeg", lambda: False)
    with pytest.raises(RuntimeError):
        await extract_audio(sample_video, str(tmp_path / "out.wav"))
```

- [ ] **Step 2: 运行测试验证失败**

```bash
.venv/Scripts/python.exe -m pytest tests/test_audio_extractor.py -v
```
Expected: FAIL(模块不存在)

- [ ] **Step 3: 创建 script/__init__.py**

```python
# -*- coding: utf-8 -*-
# 文件名: __init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 视频转口播稿模块包
```

- [ ] **Step 4: 创建 script/audio_extractor.py**

```python
# -*- coding: utf-8 -*-
# 文件名: audio_extractor.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 使用 ffmpeg 从视频提取音频(wav, 16kHz, mono, PCM 16-bit)
import os
import shutil
import asyncio
from typing import Optional

import ffmpeg

from tools import utils


def _check_ffmpeg() -> bool:
    """检测系统是否安装 ffmpeg。
    Returns:
        True 如果 ffmpeg 可用
    """
    return shutil.which("ffmpeg") is not None


async def extract_audio(video_path: str, output_path: str) -> str:
    """从视频提取音频为 wav(16kHz, mono, PCM 16-bit)。
    Args:
        video_path: 输入视频文件路径
        output_path: 输出 wav 文件路径
    Returns:
        输出 wav 文件路径
    Raises:
        RuntimeError: ffmpeg 不可用或视频文件不存在
    """
    if not _check_ffmpeg():
        raise RuntimeError("ffmpeg 未安装或不在 PATH 中,请先安装 ffmpeg")
    if not os.path.exists(video_path):
        raise RuntimeError(f"视频文件不存在: {video_path}")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    def _do_extract():
        """同步执行 ffmpeg 提取。"""
        try:
            (
                ffmpeg
                .input(video_path)
                .output(
                    output_path,
                    ac=1,              # 单声道
                    ar=16000,          # 16kHz
                    acodec="pcm_s16le",  # PCM 16-bit
                    f="wav",
                )
                .overwrite_output()
                .run(quiet=True, capture_stdout=True, capture_stderr=True)
            )
        except ffmpeg.Error as e:
            raise RuntimeError(f"ffmpeg 提取音频失败: {e.stderr.decode('utf-8', errors='replace')}")

    # 在线程池执行避免阻塞事件循环
    await asyncio.to_thread(_do_extract)
    utils.logger.info(f"[audio_extractor] 提取音频成功: {output_path}")
    return output_path
```

- [ ] **Step 5: 运行测试验证通过**

```bash
.venv/Scripts/python.exe -m pytest tests/test_audio_extractor.py -v
```
Expected: PASS(需系统已装 ffmpeg)

- [ ] **Step 6: 提交**

```bash
git add script/__init__.py script/audio_extractor.py tests/test_audio_extractor.py
git commit -m "feat: 口播稿模块-音频提取(audio_extractor)"
```

---

## Task 11: 口播稿模块 - 语音识别(transcriber.py)

**Files:**
- Create: `$ROOT/script/transcriber.py`
- Test: `$ROOT/tests/test_transcriber.py`

**Interfaces:**
- Produces: `transcribe(audio_path, model_size, language, device, compute_type) -> List[Segment]`

- [ ] **Step 1: 写失败测试 tests/test_transcriber.py**

```python
# -*- coding: utf-8 -*-
# 文件名: test_transcriber.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 语音识别单元测试
import os
import tempfile
import struct
import wave
import pytest

from script.transcriber import transcribe, Segment


def _generate_silent_wav(path: str, duration_sec: float = 1.0):
    """生成 1 秒静音 wav 文件(16kHz mono)。"""
    sample_rate = 16000
    num_samples = int(sample_rate * duration_sec)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<" + "h" * num_samples, *([0] * num_samples)))


@pytest.mark.asyncio
async def test_transcribe_returns_segments(tmp_path):
    """测试静音音频识别返回 segments 列表(可能为空但应是 list)。"""
    audio_path = str(tmp_path / "silent.wav")
    _generate_silent_wav(audio_path, 1.0)
    segments = await transcribe(audio_path, model_size="tiny", language="zh")
    assert isinstance(segments, list)


def test_segment_dataclass():
    """测试 Segment 数据类。"""
    seg = Segment(start=0.0, end=1.0, text="测试")
    assert seg.start == 0.0
    assert seg.end == 1.0
    assert seg.text == "测试"
```

- [ ] **Step 2: 运行测试验证失败**

```bash
.venv/Scripts/python.exe -m pytest tests/test_transcriber.py -v
```
Expected: FAIL

- [ ] **Step 3: 创建 script/transcriber.py**

```python
# -*- coding: utf-8 -*-
# 文件名: transcriber.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 使用 faster-whisper 进行语音识别
import asyncio
from dataclasses import dataclass
from typing import List, Optional

from tools import utils

# 模型单例缓存(按 model_size+device+compute_type 缓存)
_model_cache = {}


@dataclass
class Segment:
    """识别片段。
    Attributes:
        start: 开始时间(秒)
        end: 结束时间(秒)
        text: 识别文本
    """
    start: float
    end: float
    text: str


def _get_model(model_size: str, device: str, compute_type: str):
    """获取或加载 faster-whisper 模型(单例缓存)。
    Args:
        model_size: 模型大小 tiny|base|small|medium|large-v3
        device: 设备 auto|cpu|cuda
        compute_type: 计算类型 int8|float16|float32
    Returns:
        WhisperModel 实例
    """
    cache_key = f"{model_size}_{device}_{compute_type}"
    if cache_key not in _model_cache:
        from faster_whisper import WhisperModel
        actual_device = device
        if device == "auto":
            try:
                import torch
                actual_device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                actual_device = "cpu"
        utils.logger.info(f"[transcriber] 加载模型 {model_size} on {actual_device} ({compute_type})")
        _model_cache[cache_key] = WhisperModel(model_size, device=actual_device, compute_type=compute_type)
    return _model_cache[cache_key]


async def transcribe(
    audio_path: str,
    model_size: str = "small",
    language: str = "zh",
    device: str = "auto",
    compute_type: str = "int8",
) -> List[Segment]:
    """异步识别音频文件。
    Args:
        audio_path: wav 音频文件路径
        model_size: 模型大小
        language: 语言代码(zh/en/...)
        device: 设备
        compute_type: 计算类型
    Returns:
        Segment 列表
    """
    def _do_transcribe():
        """同步执行识别。"""
        model = _get_model(model_size, device, compute_type)
        segments_gen, info = model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            vad_filter=True,
        )
        segments = []
        for seg in segments_gen:
            segments.append(Segment(start=seg.start, end=seg.end, text=seg.text.strip()))
        return segments

    segments = await asyncio.to_thread(_do_transcribe)
    utils.logger.info(f"[transcriber] 识别完成,共 {len(segments)} 段,总时长 {segments[-1].end if segments else 0:.1f}s")
    return segments
```

- [ ] **Step 4: 运行测试验证通过**

```bash
.venv/Scripts/python.exe -m pytest tests/test_transcriber.py -v
```
Expected: PASS(首次会下载 tiny 模型约 75MB)

- [ ] **Step 5: 提交**

```bash
git add script/transcriber.py tests/test_transcriber.py
git commit -m "feat: 口播稿模块-语音识别(transcriber)"
```

---

## Task 12: 口播稿模块 - 脚本输出(script_writer.py)

**Files:**
- Create: `$ROOT/script/script_writer.py`
- Test: `$ROOT/tests/test_script_writer.py`

**Interfaces:**
- Produces: `write_script(aweme_id, segments, output_dir) -> str`

- [ ] **Step 1: 写失败测试 tests/test_script_writer.py**

```python
# -*- coding: utf-8 -*-
# 文件名: test_script_writer.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 口播稿输出单元测试
import os
import pytest

from script.transcriber import Segment
from script.script_writer import write_script


@pytest.mark.asyncio
async def test_write_script_creates_txt(tmp_path):
    """测试生成口播稿 txt 文件。"""
    segments = [
        Segment(start=0.0, end=1.0, text="你好"),
        Segment(start=1.0, end=2.0, text="世界"),
    ]
    output_path = await write_script("test_aweme_1", segments, str(tmp_path))
    assert os.path.exists(output_path)
    assert output_path.endswith("test_aweme_1_script.txt")
    with open(output_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "你好" in content
    assert "世界" in content


@pytest.mark.asyncio
async def test_write_script_empty_segments(tmp_path):
    """测试空 segments 生成空文件。"""
    output_path = await write_script("test_aweme_2", [], str(tmp_path))
    assert os.path.exists(output_path)
    with open(output_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert content == ""
```

- [ ] **Step 2: 运行测试验证失败**

```bash
.venv/Scripts/python.exe -m pytest tests/test_script_writer.py -v
```
Expected: FAIL

- [ ] **Step 3: 创建 script/script_writer.py**

```python
# -*- coding: utf-8 -*-
# 文件名: script_writer.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 将识别片段拼接为纯文字口播稿并输出
import os
from typing import List

import aiofiles

from tools import utils
from .transcriber import Segment


async def write_script(aweme_id: str, segments: List[Segment], output_dir: str) -> str:
    """将识别片段拼接为纯文字逐字稿,写入 txt 并同步到 sqlite。
    Args:
        aweme_id: 抖音视频 ID
        segments: 识别片段列表
        output_dir: 输出目录
    Returns:
        口播稿文件路径
    """
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{aweme_id}_script.txt")

    # 拼接纯文字(每段之间加空格)
    text_content = " ".join(seg.text for seg in segments if seg.text)

    async with aiofiles.open(output_path, "w", encoding="utf-8") as f:
        await f.write(text_content)

    # 同步写入 sqlite
    try:
        from store.douyin_store import save_script_to_sqlite
        await save_script_to_sqlite(aweme_id, text_content)
    except Exception as e:
        utils.logger.error(f"[script_writer] 写入 sqlite 失败: {e}")

    utils.logger.info(f"[script_writer] 口播稿已生成: {output_path} ({len(text_content)} 字)")
    return output_path
```

- [ ] **Step 4: 运行测试验证通过**

```bash
.venv/Scripts/python.exe -m pytest tests/test_script_writer.py -v
```
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add script/script_writer.py tests/test_script_writer.py
git commit -m "feat: 口播稿模块-脚本输出(script_writer)"
```

---

## Task 13: 主入口(main.py)

**Files:**
- Create: `$ROOT/main.py`

**Interfaces:**
- Consumes: crawler.DouYinCrawler, store.douyin_store, script 模块
- Produces: 完整运行入口

- [ ] **Step 1: 创建 main.py**

```python
# -*- coding: utf-8 -*-
# 文件名: main.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 项目主入口,调度抖音抓取 + 视频转口播稿
import sys
import io
import os
import asyncio
import glob
from typing import Optional

# 强制 UTF-8 输出,防止 Windows 终端中文报错
if sys.stdout and hasattr(sys.stdout, "buffer"):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "buffer"):
    if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import config
from crawler import DouYinCrawler
from tools import utils
from store.douyin_store import close_db
from store.media_store import get_video_path

crawler: Optional[DouYinCrawler] = None


async def _generate_scripts_for_downloaded_videos() -> None:
    """遍历已下载视频,生成口播稿。"""
    if not config.ENABLE_VIDEO_TO_SCRIPT:
        return
    if not config.ENABLE_GET_MEIDAS:
        utils.logger.warning("[Main] ENABLE_VIDEO_TO_SCRIPT 开启但 ENABLE_GET_MEIDAS 关闭,无视频可转")
        return

    # 检测 ffmpeg
    from script.audio_extractor import _check_ffmpeg
    if not _check_ffmpeg():
        utils.logger.error("[Main] ffmpeg 未安装,跳过口播稿生成")
        return

    from script.audio_extractor import extract_audio
    from script.transcriber import transcribe
    from script.script_writer import write_script

    media_dir = os.path.join(config.SAVE_DATA_PATH, "media")
    scripts_dir = os.path.join(config.SAVE_DATA_PATH, "scripts")
    os.makedirs(scripts_dir, exist_ok=True)

    # 遍历每个 aweme_id 目录下的 video.mp4
    for aweme_dir in os.listdir(media_dir):
        video_path = os.path.join(media_dir, aweme_dir, "video.mp4")
        if not os.path.exists(video_path):
            continue
        script_path = os.path.join(scripts_dir, f"{aweme_dir}_script.txt")
        if os.path.exists(script_path):
            utils.logger.info(f"[Main] 口播稿已存在,跳过: {aweme_dir}")
            continue
        try:
            utils.logger.info(f"[Main] 开始处理视频: {aweme_dir}")
            audio_path = os.path.join(media_dir, aweme_dir, "audio.wav")
            await extract_audio(video_path, audio_path)
            segments = await transcribe(
                audio_path,
                model_size=config.WHISPER_MODEL,
                language=config.WHISPER_LANGUAGE,
                device=config.WHISPER_DEVICE,
                compute_type=config.WHISPER_COMPUTE_TYPE,
            )
            await write_script(aweme_dir, segments, scripts_dir)
            # 删除中间音频文件
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except Exception as e:
            utils.logger.error(f"[Main] 视频 {aweme_dir} 转口播稿失败: {e}")
            continue


async def main() -> None:
    """主流程:抓取 → 转口播稿。"""
    global crawler
    crawler = DouYinCrawler()
    await crawler.start()

    # 抓取完成后生成口播稿
    await _generate_scripts_for_downloaded_videos()

    # 关闭数据库
    await close_db()
    utils.logger.info("[Main] 全部流程完成")


async def async_cleanup() -> None:
    """清理资源:关闭浏览器 + 数据库。"""
    global crawler
    if crawler:
        if getattr(crawler, "cdp_manager", None):
            try:
                await crawler.cdp_manager.cleanup(force=True)
            except Exception as e:
                error_msg = str(e).lower()
                if "closed" not in error_msg and "disconnected" not in error_msg:
                    print(f"[Main] CDP 清理错误: {e}")
        elif getattr(crawler, "browser_context", None):
            try:
                await crawler.browser_context.close()
            except Exception as e:
                error_msg = str(e).lower()
                if "closed" not in error_msg and "disconnected" not in error_msg:
                    print(f"[Main] 浏览器关闭错误: {e}")
    await close_db()


if __name__ == "__main__":
    from tools.app_runner import run
    run(main, async_cleanup, cleanup_timeout_seconds=15.0)
```

- [ ] **Step 2: 创建 tools/app_runner.py**

从 `$SRC/tools/app_runner.py` 完整复制(改元信息头)。这是 main.py 的依赖。

- [ ] **Step 3: 提交**

```bash
git add main.py tools/app_runner.py
git commit -m "feat: 主入口(main.py)调度抓取+口播稿"
```

---

## Task 14: 补充工具依赖文件

**Files:**
- Create: `$ROOT/tools/async_file_writer.py`(若 cdp_browser 依赖)
- Verify: 所有 import 无缺失

- [ ] **Step 1: 检查缺失依赖**

```bash
.venv/Scripts/python.exe -c "import crawler; import store.douyin_store; import script.audio_extractor; import script.transcriber; import script.script_writer; print('OK')"
```

- [ ] **Step 2: 补齐缺失文件**

若报 `ModuleNotFoundError`,根据原项目对应文件复制精简版。常见可能需要:
- `tools/words.py`(wordcloud 用,本项目不需要,不复制)
- `tools/file_header_manager.py`(若 cdp_browser 依赖)
- `tools/easing.py`(若 slider_util 依赖)

逐个检查 import,补齐。

- [ ] **Step 3: 提交**

```bash
git add -A
git commit -m "fix: 补齐工具依赖文件"
```

---

## Task 15: 集成验证

- [ ] **Step 1: 安装依赖**

```bash
cd DouyinCrawler2Script
uv venv
.venv/Scripts/python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
.venv/Scripts/python.exe -m playwright install chromium
```

- [ ] **Step 2: 运行全部单元测试**

```bash
.venv/Scripts/python.exe -m pytest tests/ -v
```
Expected: 全部 PASS

- [ ] **Step 3: 创建 .env 并配置测试视频**

复制 `.env.example` 为 `.env`,设置 `CRAWLER_TYPE=detail`、`DY_SPECIFIED_ID_LIST=<一个真实抖音视频ID>`、`ENABLE_GET_MEIDAS=true`、`ENABLE_VIDEO_TO_SCRIPT=true`。

- [ ] **Step 4: 运行端到端测试**

```bash
.venv/Scripts/python.exe main.py
```
Expected:
- 浏览器启动并扫码登录
- 抓取视频详情
- 下载视频到 `data/media/{aweme_id}/video.mp4`
- 提取音频
- whisper 识别
- 生成 `data/scripts/{aweme_id}_script.txt`
- sqlite 中 aweme/script 表有数据

- [ ] **Step 5: 验证数据**

```bash
.venv/Scripts/python.exe -c "import sqlite3; c=sqlite3.connect('data/sqlite/douyin.db'); print(c.execute('SELECT aweme_id,title FROM aweme').fetchall()); print(c.execute('SELECT aweme_id,char_count FROM script').fetchall())"
```

- [ ] **Step 6: 更新记录.md 并提交**

```bash
git add 记录.md
git commit -m "docs: 更新工作记录,项目完成"
```

---

## 计划自审

### 规格覆盖检查
- ✓ 抖音 search/detail/creator 三模式 → Task 6(crawler/core.py 复制原逻辑)
- ✓ jsonl + sqlite 存储 → Task 7
- ✓ 视频媒体下载 → Task 7(media_store)+ Task 6(core 调用)
- ✓ 评论抓取 → Task 6(core 原逻辑)
- ✓ 视频转口播稿 → Task 10/11/12
- ✓ CDP 模式 → Task 9
- ✓ 代理池 → Task 8
- ✓ .env / .gitignore / requirements.txt / 记录.md / 日志 → Task 1/2
- ✓ 元信息头 / 文档注释 → 全局约束 + 每个文件示例

### 占位符扫描
- 无 TBD/TODO,所有步骤有具体代码或明确的复制源

### 类型一致性
- `extract_audio` → `transcribe` → `write_script` 参数类型一致(Segment dataclass)
- `store.douyin_store` 函数签名与 crawler/core.py 调用一致
- `get_video_path` 在 media_store 定义,main.py 使用

### 已知风险
- Task 9 cdp_browser 可能依赖未列出的 tools 文件,Task 14 预留了补齐步骤
- faster-whisper 首次下载模型较慢,Task 15 Step 4 端到端测试会触发

---

计划完成。
