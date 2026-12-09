import csv
import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Set, Tuple
'''
先把最常用的 CSV 追加写入 + 跨次运行去重 和 JSONL 存储 封装好；所有存储类都遵循 BaseStorage 的三个方法
以后你要接 SQLite / MySQL 时，只需要在这里加一个 SqliteStorage 或 MysqlStorage 子类
业务爬虫代码一行都不用改
'''

class BaseStorage(ABC):
    """存储层抽象基类，后续扩展 SQLite / MySQL 只需继承此类。"""

    @abstractmethod
    def load_existing_keys(self, key_fn: Callable[[Dict], Tuple]) -> Set[Tuple]:
        """启动时加载历史去重键集合，支持断点续传。"""

    @abstractmethod
    def save_batch(self, items: List[Dict]) -> int:
        """批量写入数据，返回实际写入条数。"""


class CsvStorage(BaseStorage):
    """支持 utf-8-sig 编码、追加写入与跨次去重的 CSV 存储器。"""

    def __init__(self, file_path: Path, fieldnames: List[str]):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.fieldnames = fieldnames

    def load_existing_keys(self, key_fn: Callable[[Dict], Tuple]) -> Set[Tuple]:
        keys: Set[Tuple] = set()
        if not self.file_path.exists() or self.file_path.stat().st_size == 0:
            return keys

        with self.file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                keys.add(key_fn(row))
        return keys

    def save_batch(self, items: List[Dict]) -> int:
        if not items:
            return 0

        file_exists = self.file_path.exists() and self.file_path.stat().st_size > 0
        with self.file_path.open("a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.fieldnames, extrasaction="ignore")
            if not file_exists:
                writer.writeheader()
            writer.writerows(items)
        return len(items)


class JsonlStorage(BaseStorage):
    """每行一条 JSON，适合保存嵌套结构（如智联岗位标签列表、完整长文本）。"""

    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def load_existing_keys(self, key_fn: Callable[[Dict], Tuple]) -> Set[Tuple]:
        keys: Set[Tuple] = set()
        if not self.file_path.exists():
            return keys

        with self.file_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    keys.add(key_fn(json.loads(line)))
        return keys

    def save_batch(self, items: List[Dict]) -> int:
        if not items:
            return 0

        with self.file_path.open("a", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        return len(items)