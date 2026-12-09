from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from lxml import etree
from bs4 import BeautifulSoup

from core.config import DATA_DIR, DEFAULT_HTTP_ENGINE
from core.http_client import HttpClient
from core.logger import get_logger
from core.storage import BaseStorage, CsvStorage

'''
采用模板方法模式：把“加载历史去重键 --> 按页循环 --> 更新 Referer --> 发请求
--> 反爬拦截检测 --> 解析 --> 去重 --> 逐页落盘 --> 随机延时”
固化在 run() 里，子类只关注“URL 怎么拼”和“页面怎么解析”。
'''
class BaseSpider(ABC):
    """所有业务爬虫的通用基类。"""

    # 子类按需覆盖以下类属性
    name: str = "base_spider"
    engine: str = DEFAULT_HTTP_ENGINE          # "requests" 或 "curl_cffi"
    fields: List[str] = []                     # 输出字段顺序（CSV 表头）
    sleep_range: Tuple[float, float] = (2.0, 4.0)
    encoding: str = "utf-8"

    def __init__(
        self,
        cookie: str = "",
        headers: Optional[Dict[str, str]] = None,
        storage: Optional[BaseStorage] = None,
    ):
        self.logger = get_logger(self.name)
        self.client = HttpClient(
            engine=self.engine,
            headers=headers,
            cookie=cookie,
            sleep_range=self.sleep_range,
            logger_name=self.name,
        )
        # 默认使用 CSV 存储到 data/<name>.csv，也支持外部注入 JsonlStorage 或数据库存储
        self.storage = storage or CsvStorage(DATA_DIR / f"{self.name}.csv", self.fields)

    # ---------- 常用解析快捷方法 ----------
    @staticmethod
    def to_xpath_tree(html: str):
        return etree.HTML(html)

    @staticmethod
    def to_soup(html: str):
        return BeautifulSoup(html, "html.parser")

    # ---------- 子类必须实现的方法 ----------
    @abstractmethod
    def build_url(self, page: int) -> str:
        """根据页码构造目标 URL。"""

    @abstractmethod
    def parse_page(self, response, page: int) -> List[Dict]:
        """解析单页响应，返回字典列表。"""

    # ---------- 子类可选重写的钩子方法 ----------
    def get_dedup_key(self, item: Dict) -> Tuple:
        """
        生成单条记录的去重键（统一转字符串，保证与 CSV 读回的值类型一致）。
        子类可重写为更精准的业务主键，如 (item["job_number"],)。
        """
        return tuple(str(item.get(field) or "") for field in self.fields)

    def is_blocked(self, response) -> bool:
        """反爬/验证码检测钩子：返回 True 时立即中止任务以保护账号和 IP。"""
        text_lower = response.text.lower()
        block_signals = ("verify", "captcha", "安全验证", "访问过于频繁", "请完成验证")
        return len(response.text) < 5000 and any(sig in text_lower for sig in block_signals)

    # ---------- 通用翻页调度主流程 ----------
    def run(self, start_page: int = 1, end_page: int = 1) -> int:
        """执行抓取任务，返回本次新写入的总条数。"""
        seen_keys = self.storage.load_existing_keys(self.get_dedup_key)
        self.logger.info(
            "任务启动 [%s] | 引擎=%s | 页码=%d~%d | 已有历史去重记录=%d 条",
            self.name, self.engine, start_page, end_page, len(seen_keys),
        )

        total_saved = 0
        prev_url = ""

        with self.client:
            for page in range(start_page, end_page + 1):
                url = self.build_url(page)
                if prev_url:
                    self.client.set_referer(prev_url)

                self.logger.info("正在抓取第 %d/%d 页：%s", page, end_page, url)
                response = self.client.get(url, encoding=self.encoding)
                if response is None:
                    self.logger.error("第 %d 页获取失败，任务提前终止（下次可从 start_page=%d 续传）", page, page)
                    break

                if self.is_blocked(response):
                    self.logger.error(
                        "第 %d 页疑似触发安全验证（最终 URL：%s），立即止损退出",
                        page, response.url,
                    )
                    break

                items = self.parse_page(response, page)
                if not items:
                    self.logger.warning("第 %d 页未解析到任何数据，可能已达末页或结构变更，停止抓取", page)
                    break

                # 去重过滤
                fresh_items = []
                for item in items:
                    key = self.get_dedup_key(item)
                    if key not in seen_keys:
                        seen_keys.add(key)
                        fresh_items.append(item)

                saved = self.storage.save_batch(fresh_items)
                total_saved += saved
                self.logger.info(
                    "第 %d 页完成：解析 %d 条，去重后新写入 %d 条（累计新写入 %d 条）",
                    page, len(items), saved, total_saved,
                )

                prev_url = url
                if page < end_page:
                    self.client.polite_sleep()

        self.logger.info("任务结束 [%s] | 本次共新写入 %d 条数据", self.name, total_saved)
        return total_saved