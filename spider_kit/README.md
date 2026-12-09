# Spider Kit — 轻量级 Python 通用爬虫模板

一个面向日常学习与实战项目的轻量级 Python 爬虫工程模板。通过将**通用基础设施**（请求引擎、指纹模拟、自动重试、日志、去重、落盘）与**具体网站解析逻辑**解耦，让你在面对新站点时只需专注编写核心解析代码，大幅提升开发与维护效率。

---

## 核心特性

* **双请求引擎一键切换**：内置 `requests`（轻量静态站）与 `curl_cffi`（支持 TLS/HTTP2 浏览器指纹模拟，应对强反爬站），通过类属性 `engine` 即可切换。
* **稳健的网络层封装**：支持自动指数退避重试（针对超时、429、5xx 等临时异常）、随机礼貌延时、动态更新 `Referer` 及代理配置。
* **断点续传与跨次自动去重**：逐页追加落盘，启动时自动加载历史去重键；哪怕中途因网络或验证码中断，调整 `start_page` 即可无缝续传且不产生重复数据。
* **配置与代码分离**：基于 `python-dotenv` 管理 `.env`，将 Cookie、代理地址等敏感信息隔离在本地，避免误上传至 GitHub。
* **双通道滚动日志**：同时输出到终端与 `logs/` 目录下的滚动日志文件（单文件上限 5MB，自动保留 3 份备份），方便追踪长时间抓取任务。
* **可扩展存储架构**：内置 `CsvStorage`（`utf-8-sig` 编码，Excel 打开不乱码）与 `JsonlStorage`，并预留 `BaseStorage` 抽象基类，便于后续平滑接入 SQLite / MySQL。

---

## 目录结构

```text
spider_kit/
├── core/                      # 通用底座（稳定复用，随项目复杂度持续升级）
│   ├── __init__.py
│   ├── config.py              # 路径管理与 .env 环境变量加载
│   ├── logger.py              # 控制台 + 滚动文件双通道日志
│   ├── http_client.py         # 统一请求器（requests / curl_cffi 切换与重试）
│   ├── storage.py             # 存储层（CSV / JSONL 追加写入与跨次去重）
│   └── base_spider.py         # 爬虫基类（翻页调度、反爬检测、断点续传）
├── spiders/                   # 业务爬虫目录（每爬一个新网站，只在这里加文件）
│   ├── __init__.py
│   └── ershoufang_58.py       # 示例：58 同城二手房爬虫
├── data/                      # 数据输出目录（已被 .gitignore 忽略）
├── logs/                      # 日志输出目录（已被 .gitignore 忽略）
├── .env                       # 本地真实配置：Cookie / 代理（切忌上传 GitHub）
├── .env.example               # 环境变量模板（提交到 GitHub 供对照）
├── .gitignore                 # Git 忽略规则
├── requirements.txt           # 项目依赖清单
├── README.md                  # 项目说明文档
└── main.py                    # 统一启动入口
```

---

## 快速开始

### 1. 创建虚拟环境并安装依赖

```bash
# 创建并激活虚拟环境（macOS / Linux）
python3 -m venv .venv
source .venv/bin/activate

# 安装所需第三方库
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，按需填入本地代理或目标网站的 Cookie：

```bash
cp .env.example .env
```

`.env` 示例：

```ini
# 默认请求引擎：requests 或 curl_cffi
HTTP_ENGINE=requests
# curl_cffi 浏览器指纹（如 chrome / firefox）
IMPERSONATE=chrome
# 代理地址（不需要时留空）
PROXY_URL=
# 各站点 Cookie（按需新增）
COOKIE_58=
COOKIE_DOUBAN=
```

### 3. 运行示例爬虫

```bash
python main.py
```

运行后：
* 实时进度会在终端输出，同时写入 `logs/ershoufang_58_hz.log`。
* 抓取结果会逐页追加保存到 `data/ershoufang_58_hz.csv`。

---

## 如何快速新增一个爬虫

以后每接一个新网站，只需 **3 步**：

### 第一步：在 `spiders/` 下新建爬虫文件

继承 `BaseSpider`，配置类属性并实现 `build_url()` 与 `parse_page()` 两个方法：

```python
from typing import Dict, List
from core.base_spider import BaseSpider


class DemoSpider(BaseSpider):
    name = "demo_site"
    engine = "curl_cffi"                 # 常规站用 "requests"，强反爬站用 "curl_cffi"
    sleep_range = (2.0, 4.0)             # 翻页随机休眠区间（秒）
    fields = ["标题", "链接", "页码"]      # 输出字段与 CSV 表头顺序

    def build_url(self, page: int) -> str:
        return f"https://example.com/list?page={page}"

    def parse_page(self, response, page: int) -> List[Dict]:
        tree = self.to_xpath_tree(response.text)  # 也可用 self.to_soup(response.text)
        items = []
        for node in tree.xpath("//div[@class='item']"):
            items.append({
                "标题": node.xpath("string(.//h2)").strip(),
                "链接": node.xpath("string(.//a/@href)").strip(),
                "页码": page,
            })
        return items
```

*(可选)* 如需自定义去重规则或反爬判定，直接重写 `get_dedup_key(self, item)` 或 `is_blocked(self, response)` 即可。

### 第二步：如需 JSONL 存储，初始化时注入即可

```python
from core.config import DATA_DIR
from core.storage import JsonlStorage

storage = JsonlStorage(DATA_DIR / "demo_site.jsonl")
spider = DemoSpider(storage=storage)
```

### 第三步：在 `main.py` 中启动

```python
from spiders.demo_site import DemoSpider

if __name__ == "__main__":
    spider = DemoSpider()
    spider.run(start_page=1, end_page=5)
```

---

## 核心模块说明

| 模块 | 职责 |
| :--- | :--- |
| `core/config.py` | 统一管理项目路径（`DATA_DIR`、`LOG_DIR`）并通过 `get_env()` 读取 `.env` 配置。 |
| `core/logger.py` | 提供 `get_logger(name)`，统一控制台与滚动文件日志格式。 |
| `core/http_client.py` | 封装 `HttpClient`，支持 `requests` / `curl_cffi` 切换、自动退避重试、代理与随机休眠。 |
| `core/storage.py` | 定义 `BaseStorage` 接口，内置 `CsvStorage` 与 `JsonlStorage`。 |
| `core/base_spider.py` | 固化“加载历史去重键 → 翻页请求 → 反爬检测 → 解析 → 去重 → 逐页落盘”的主流程。 |

---

## 后续演进路线

随着项目复杂度提升，可按需在对应模块插拔扩展，不影响已有爬虫：

* **关系型数据库落库**：在 `core/storage.py` 中新增 `SqliteStorage` / `MysqlStorage` 继承 `BaseStorage`。
* **动态渲染站点**：新增 `core/browser_client.py` 封装 Playwright，提供与 `HttpClient` 一致的接口。
* **详情页二次抓取 / 链式翻页**：在 `BaseSpider` 中扩展 `parse_next_url()` 与 `parse_detail()` 钩子。
* **高并发提速**：在 `HttpClient` 中引入 `curl_cffi` 的 `AsyncSession` 配合 `asyncio.Semaphore`。
* **通用数据清洗**：新增 `core/cleaners.py` 沉淀薪资、面积、时间、HTML 标签清理等复用函数。

---

## 注意事项与合规提示

1. **保护敏感信息**：切勿将包含个人 Cookie、账号密码或代理鉴权的 `.env` 文件提交到 Git 仓库。
2. **控制抓取频率**：合理设置 `sleep_range`，先用小页数（如 `end_page=3`）验证解析逻辑，再扩大范围，避免给目标服务器造成压力。
3. **合规使用**：仅用于学习研究与公开信息采集，请遵守目标网站的 `robots.txt` 协议及相关法律法规，切勿采集或传播个人隐私数据。