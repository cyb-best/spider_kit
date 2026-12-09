import random
import time
from typing import Dict, Optional, Tuple
import requests
'''
这是整个模板最核心的提效模块：
双引擎无缝切换： 常规静态站点用 requests；遇到像智联招聘那样校验 TLS/HTTP2 指纹的站点，只需把参数改成 engine="curl_cffi" 即可模拟真实 Chrome 握手。
保持指纹与请求头一致： 开启 curl_cffi 的 impersonate 时会自动补全配套浏览器请求头，因此模板仅在 requests 模式下注入默认 User-Agent，避免 curl_cffi 出现指纹与 UA 不匹配。
统一指数退避重试： 针对连接异常以及常见的临时性状态码（408, 429, 500, 502, 503, 504）自动退避重试并附加随机抖动，对 403/404 等非临时错误则快速失败。
'''
from core.config import (
    DEFAULT_HTTP_ENGINE,
    DEFAULT_IMPERSONATE,
    DEFAULT_PROXY_URL,
    DEFAULT_TIMEOUT,
    DEFAULT_USER_AGENT,
)
from core.logger import get_logger

RETRY_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class HttpClient:
    """支持 requests 与 curl_cffi 切换的通用 HTTP 会话封装。"""

    def __init__(
        self,
        engine: str = DEFAULT_HTTP_ENGINE,
        impersonate: str = DEFAULT_IMPERSONATE,
        headers: Optional[Dict[str, str]] = None,
        cookie: str = "",
        proxy: str = DEFAULT_PROXY_URL,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        backoff_base: float = 1.5,
        sleep_range: Tuple[float, float] = (2.0, 4.0),
        logger_name: str = "http_client",
    ):
        self.engine = engine.lower()
        self.impersonate = impersonate
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.sleep_range = sleep_range
        self.logger = get_logger(logger_name)

        self.proxies = {"http": proxy, "https": proxy} if proxy else None
        self.session, self._request_exc = self._build_session(headers, cookie)

    def _build_session(self, headers: Optional[Dict[str, str]], cookie: str):
        """按指定引擎初始化底层 Session 与对应异常基类。"""
        merged_headers = dict(headers or {})
        if cookie:
            merged_headers["Cookie"] = cookie

        if self.engine == "curl_cffi":
            from curl_cffi import requests as cffi_requests
            from curl_cffi.requests.exceptions import RequestException as CffiRequestException

            # 开启 impersonate 后由 curl_cffi 自动生成配套浏览器 UA，仅追加自定义头（如 Cookie/Referer）
            session = cffi_requests.Session(impersonate=self.impersonate)
            if merged_headers:
                session.headers.update(merged_headers)
            return session, CffiRequestException

        if self.engine == "requests":
            merged_headers.setdefault("User-Agent", DEFAULT_USER_AGENT)
            session = requests.Session()
            session.headers.update(merged_headers)
            return session, requests.RequestException

        raise ValueError(f"不支持的请求引擎: {self.engine}，可选值：'requests' 或 'curl_cffi'")

    def set_referer(self, referer: str) -> None:
        """动态更新 Referer，模拟真实页面跳转。"""
        if referer:
            self.session.headers["Referer"] = referer

    def polite_sleep(self) -> None:
        """按配置区间随机休眠，降低触发频率风控的概率。"""
        low, high = self.sleep_range
        if high > 0:
            delay = random.uniform(low, high)
            self.logger.debug("休眠 %.2f 秒...", delay)
            time.sleep(delay)

    def request(self, method: str, url: str, encoding: str = "utf-8", **kwargs):
        """发送带自动退避重试的 HTTP 请求，失败时返回 None。"""
        kwargs.setdefault("timeout", self.timeout)
        if self.proxies and "proxies" not in kwargs:
            kwargs["proxies"] = self.proxies

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.request(method.upper(), url, **kwargs)

                if response.status_code in RETRY_STATUS_CODES:
                    self.logger.warning(
                        "[%s] 状态码 %d（第 %d/%d 次），准备重试",
                        url, response.status_code, attempt, self.max_retries,
                    )
                    if attempt < self.max_retries:
                        self._backoff_sleep(attempt)
                        continue
                    return None

                response.raise_for_status()
                if encoding:
                    response.encoding = encoding
                return response

            except self._request_exc as e:
                self.logger.warning(
                    "[%s] 请求异常（第 %d/%d 次）：%s",
                    url, attempt, self.max_retries, e,
                )
                if attempt < self.max_retries:
                    self._backoff_sleep(attempt)

        self.logger.error("[%s] 重试 %d 次后仍失败，跳过该请求", url, self.max_retries)
        return None

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def _backoff_sleep(self, attempt: int) -> None:
        delay = self.backoff_base * (2 ** (attempt - 1)) + random.uniform(0.2, 0.8)
        time.sleep(delay)

    def close(self) -> None:
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()