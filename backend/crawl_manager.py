# -*- coding: utf-8 -*-
# 文件名: crawl_manager.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抓取任务管理器单例(子进程启动 / 状态判定 / JSON 持久化)
"""
职责:
- 通过子进程方式启动 main.py(env 覆盖 CRAWLER_TYPE=creator + DY_CREATOR_ID_LIST=<url>),
  复用现有抓取流程, 不修改 crawler/ 与 main.py
- 内存字典存子进程句柄(_processes)与任务元数据(_tasks), JSON 文件持久化元数据
- 状态判定: 内存句柄 returncode 判 running/done/failed; 内存无句柄且 JSON 记录 running 标 interrupted
- 已抓取视频数: 基线差值法(当前 aweme COUNT(*) - 任务启动时 baseline_count)
- 并发限制: 同一时刻只允许 1 个抓取任务(避免浏览器实例与 SQLite 写入冲突)

启动子进程示例:
    env = os.environ.copy()
    env["CRAWLER_TYPE"] = "creator"
    env["DY_CREATOR_ID_LIST"] = url
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "main.py", cwd=项目根, env=env
    )
"""
import asyncio
import json
import logging
import os
import subprocess
import sys
import time
import uuid

# 将项目根目录加入 sys.path, 保证 `from crawler.help import ...` 与 `from backend.db import ...` 可导入
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.db import get_db  # noqa: E402
from crawler.help import parse_creator_info_from_url  # noqa: E402

logger = logging.getLogger("backend.crawl_manager")

# 任务元数据持久化路径(项目根目录下 data/crawl_tasks.json)
_TASKS_FILE = os.path.join(_PROJECT_ROOT, "data", "crawl_tasks.json")


class CrawlManager:
    """抓取任务管理器(单例)。

    核心状态:
        _processes: dict[task_id, asyncio.subprocess.Process], 进程句柄仅存内存
        _tasks: dict[task_id, dict], 任务元数据(与 JSON 同步)

    使用方式:
        from backend.crawl_manager import crawl_manager
        task = await crawl_manager.start_crawl(url)
        status = await crawl_manager.get_status(task["task_id"])
    """

    def __init__(self) -> None:
        """初始化管理器。

        核心逻辑:
            - 创建空 _processes / _tasks 字典
            - 记录 JSON 持久化路径(用 os.path 推算, 不硬编码)
            - 同步加载历史任务(不填充 _processes, 句柄仅内存)
        """
        # 子进程句柄: task_id -> Process(仅内存, uvicorn 重启后丢失)
        self._processes: dict = {}
        # 任务元数据: task_id -> dict(与 JSON 同步)
        self._tasks: dict = {}
        # JSON 持久化路径
        self._tasks_file_path: str = _TASKS_FILE
        # 同步加载历史任务(JSON -> _tasks)
        self._load_tasks_sync()
        logger.info("CrawlManager 初始化完成, 历史任务数: %d", len(self._tasks))

    async def start_crawl(self, url: str) -> dict:
        """启动一个抓取任务(子进程方式, 日志重定向 / 30min 超时 / watcher 异步监控)。

        Args:
            url: 抖音博主主页链接或 sec_user_id
        Returns:
            dict: 任务元数据(task_id/url/sec_user_id/status/started_at/baseline_count/
                  pid/log_path/error 等)
        Raises:
            RuntimeError: 已有抓取任务运行中(并发限制)
            ValueError: 无法解析博主链接(无 sec_user_id 或格式非法)
        核心逻辑:
            1. 并发校验: is_running() 为 True 抛 RuntimeError
            2. URL 解析: parse_creator_info_from_url(url) 提取 sec_user_id, 失败抛 ValueError
            3. 基线记录: SELECT COUNT(*) FROM aweme 作为 baseline_count
            4. 提前生成 task_id, 创建子进程日志文件(logs/crawl_<task_id>.log)
            5. 启动子进程: asyncio.create_subprocess_exec(sys.executable, "main.py",
               cwd=项目根, env=..., stdout=log_file, stderr=subprocess.STDOUT)
            6. 存元数据到 _tasks 与 _processes, 持久化 JSON
            7. 启动 watcher task 异步监控(30min 超时 → terminate → kill)
            8. 返回 task 副本
        """
        # 1. 并发校验
        if self.is_running():
            raise RuntimeError("已有抓取任务运行中")

        # 2. URL 解析(复用 crawler.help.parse_creator_info_from_url)
        try:
            info = parse_creator_info_from_url(url)
            sec_user_id = info.sec_user_id
        except Exception as e:
            logger.warning("URL 解析失败 url=%r: %s", url, e)
            raise ValueError("无法解析博主链接")
        if not sec_user_id:
            logger.warning("URL 解析得到空 sec_user_id url=%r", url)
            raise ValueError("无法解析博主链接")
        # sec_user_id 格式校验: 抖音 sec_user_id 固定以 "MS4wLjABAAAA" 开头
        # (parse_creator_info_from_url 会把任意非 http 且不含 douyin.com 的字符串当作 sec_user_id,
        # 需额外校验避免垃圾输入启动无效抓取子进程)
        if not sec_user_id.startswith("MS4wLjABAAAA"):
            logger.warning("sec_user_id 格式非法 sec_user_id=%r", sec_user_id)
            raise ValueError("无法解析博主链接")

        # 3. 记录基线(当前 aweme 表总数)
        db = await get_db()
        cur = await db.execute("SELECT COUNT(*) AS c FROM aweme")
        row = await cur.fetchone()
        baseline_count = row["c"] if row else 0
        logger.info(
            "启动抓取 url=%r sec_user_id=%s baseline_count=%d",
            url, sec_user_id, baseline_count,
        )

        # 4. 提前生成 task_id, 创建子进程日志文件(二进制追加, 无缓冲, 便于实时 tail)
        task_id = str(uuid.uuid4())
        log_dir = os.path.join(_PROJECT_ROOT, "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, f"crawl_{task_id}.log")
        log_file = open(log_path, "ab", buffering=0)

        # 5. 启动子进程: stdout/stderr 重定向到日志文件(继承当前环境变量,
        #    仅覆盖 CRAWLER_TYPE=creator 与 DY_CREATOR_ID_LIST=url)
        env = os.environ.copy()
        env["CRAWLER_TYPE"] = "creator"
        env["DY_CREATOR_ID_LIST"] = url
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "main.py",
            cwd=_PROJECT_ROOT,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        logger.info("子进程已启动 pid=%s url=%r log=%s", proc.pid, url, log_path)

        # 6. 存元数据(含 log_path 便于前端读取日志)
        task = {
            "task_id": task_id,
            "url": url,
            "sec_user_id": sec_user_id,
            "status": "running",
            "started_at": time.time(),
            "finished_at": None,
            "baseline_count": baseline_count,
            "pid": proc.pid,
            "error": None,
            "log_path": log_path,
        }
        self._processes[task_id] = proc
        self._tasks[task_id] = task
        await self._save_tasks()

        # 7. 启动 watcher task 异步监控(30min 超时保护 + 句柄清理)
        asyncio.create_task(self._watcher(task_id, proc, timeout=1800))

        # 返回副本(避免外部修改内部状态)
        return dict(task)

    async def _watcher(self, task_id: str, proc: asyncio.subprocess.Process, timeout: int = 1800) -> None:
        """子进程监控器: 等待结束 / 超时终止 / 清理句柄。

        Args:
            task_id: 任务 ID
            proc: 子进程句柄(asyncio.subprocess.Process)
            timeout: 超时秒数, 默认 1800(=30min)
        核心逻辑:
            - await proc.wait() 带 timeout, 超时则 terminate(等 1s)→kill 兜底
            - 同步状态到 _tasks 并持久化(running→done/failed)
            - finally 清理 _processes 中的句柄, 避免内存增长
        """
        task = self._tasks.get(task_id)
        if task is None:
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            # 超时: 先 terminate, 等 1s, 仍不退出则 kill
            logger.warning("子进程超时 task_id=%s, 尝试 terminate", task_id)
            try:
                proc.terminate()
                await asyncio.sleep(1)
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
            except Exception as e:
                logger.error("终止子进程失败 task_id=%s: %s", task_id, e)
            if task["status"] == "running":
                task["status"] = "failed"
                task["finished_at"] = time.time()
                task["error"] = f"子进程超时({timeout // 60}min)"
                await self._save_tasks()
                logger.warning("任务超时失败 task_id=%s", task_id)
        else:
            # 正常结束: 同步状态(get_status 也会处理, 这里是兜底)
            rc = proc.returncode
            if task["status"] == "running":
                if rc == 0:
                    task["status"] = "done"
                else:
                    task["status"] = "failed"
                    task["error"] = f"子进程退出码: {rc}"
                task["finished_at"] = time.time()
                await self._save_tasks()
                logger.info("任务结束 task_id=%s status=%s rc=%s", task_id, task["status"], rc)
        finally:
            # 清理进程句柄(避免 _processes 字典长期增长)
            self._processes.pop(task_id, None)

    async def get_status(self, task_id: str) -> dict:
        """查询任务状态与已抓取视频数。

        Args:
            task_id: 任务 ID
        Returns:
            dict: {task_id, url, sec_user_id, status, started_at, finished_at,
                   baseline_count, pid, error, crawled_count}
        Raises:
            KeyError: 任务不存在
        核心逻辑:
            - 内存有句柄: 用 proc.returncode 判定(running=None / done=0 / failed=非0),
              状态变更时更新 task 并持久化
            - 内存无句柄: 若 JSON 记录 status=="running" 改为 "interrupted"(服务重启导致)
            - 计算 crawled_count = max(0, 当前 aweme COUNT(*) - baseline_count)
            - 返回 task 副本附加 crawled_count 字段(不修改原 task)
        """
        task = self._tasks.get(task_id)
        if task is None:
            raise KeyError(task_id)

        proc = self._processes.get(task_id)
        if proc is not None:
            # 内存有句柄: 用 returncode 判定状态
            rc = proc.returncode
            if rc is None:
                # 仍在运行
                if task["status"] != "running":
                    task["status"] = "running"
            elif rc == 0:
                # 正常结束
                if task["status"] != "done":
                    task["status"] = "done"
                    task["finished_at"] = time.time()
                    await self._save_tasks()
                    logger.info("任务完成 task_id=%s", task_id)
            else:
                # 异常结束(非0退出码)
                if task["status"] != "failed":
                    task["status"] = "failed"
                    task["finished_at"] = time.time()
                    task["error"] = f"子进程退出码: {rc}"
                    await self._save_tasks()
                    logger.warning("任务失败 task_id=%s rc=%s", task_id, rc)
        else:
            # 内存无句柄: 服务重启导致, 若 JSON 记录 running 则标记 interrupted
            if task["status"] == "running":
                task["status"] = "interrupted"
                task["finished_at"] = time.time()
                await self._save_tasks()
                logger.info("任务标记为 interrupted task_id=%s", task_id)

        # 计算已抓取视频数(基线差值法)
        db = await get_db()
        cur = await db.execute("SELECT COUNT(*) AS c FROM aweme")
        row = await cur.fetchone()
        current = row["c"] if row else 0
        crawled_count = max(0, current - task["baseline_count"])

        # 返回副本并附加 crawled_count(不修改原 task)
        result = dict(task)
        result["crawled_count"] = crawled_count
        return result

    def list_tasks(self, limit: int = 20) -> list:
        """返回近期任务列表(按 started_at 降序)。

        Args:
            limit: 返回条数上限, 默认 20
        Returns:
            list[dict]: 任务元数据列表(副本), 按 started_at 降序
        核心逻辑:
            - 按 started_at 降序排序 _tasks.values()
            - 截取前 limit 条, 返回副本避免外部修改内部状态
        """
        sorted_tasks = sorted(
            self._tasks.values(),
            key=lambda t: t.get("started_at", 0),
            reverse=True,
        )
        return [dict(t) for t in sorted_tasks[:limit]]

    def is_running(self) -> bool:
        """检查是否有抓取任务运行中(用于并发限制)。

        Returns:
            bool: True 表示有任务运行中
        核心逻辑:
            - 遍历 _processes, 任一 proc.returncode is None 则 True
            - 同时清理已结束的: 把 returncode 非 None 的状态更新到 _tasks 并持久化
            - 全部已结束则返回 False
        """
        running = False
        changed = False
        for task_id, proc in self._processes.items():
            rc = proc.returncode
            if rc is None:
                running = True
                continue
            # 已结束, 同步状态到 _tasks
            task = self._tasks.get(task_id)
            if task is not None and task["status"] == "running":
                if rc == 0:
                    task["status"] = "done"
                else:
                    task["status"] = "failed"
                    task["error"] = f"子进程退出码: {rc}"
                task["finished_at"] = task.get("finished_at") or time.time()
                changed = True
                logger.info("清理已结束任务 task_id=%s status=%s", task_id, task["status"])
        # 注意: is_running 是同步方法, 无法 await _save_tasks, 这里同步写文件兜底
        if changed:
            try:
                self._save_tasks_sync()
            except Exception as e:
                logger.warning("同步持久化任务失败: %s", e)
        return running

    async def _save_tasks(self) -> None:
        """异步持久化任务元数据到 JSON 文件。

        核心逻辑:
            - 确保 data/ 目录存在(os.makedirs exist_ok=True)
            - 序列化 _tasks 字典写入 JSON(task 内字段均为可序列化类型)
        """
        os.makedirs(os.path.dirname(self._tasks_file_path), exist_ok=True)
        tmp_path = self._tasks_file_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self._tasks, f, ensure_ascii=False, indent=2)
        # 原子替换(Windows 支持 os.replace)
        os.replace(tmp_path, self._tasks_file_path)

    def _save_tasks_sync(self) -> None:
        """同步持久化任务元数据到 JSON 文件(供 is_running 同步方法调用)。

        核心逻辑:
            - 确保 data/ 目录存在
            - 直接写 JSON(原子替换)
        """
        os.makedirs(os.path.dirname(self._tasks_file_path), exist_ok=True)
        tmp_path = self._tasks_file_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self._tasks, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self._tasks_file_path)

    def _load_tasks_sync(self) -> None:
        """同步加载历史任务元数据(从 JSON 填充 _tasks)。

        核心逻辑:
            - JSON 文件不存在则跳过(首次启动)
            - 读取并解析为 dict, 填充 _tasks(不填充 _processes, 句柄仅内存)
            - 解析异常时记录日志并跳过, 不抛异常(避免阻塞服务启动)
        """
        if not os.path.isfile(self._tasks_file_path):
            return
        try:
            with open(self._tasks_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._tasks.update(data)
                logger.info("加载历史任务 %d 条", len(data))
        except Exception as e:
            logger.warning("加载历史任务失败(忽略): %s", e)


# 模块级单例
crawl_manager = CrawlManager()
