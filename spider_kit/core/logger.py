import logging
from logging.handlers import RotatingFileHandler
from core.config import LOG_DIR

'''
用标准库 logging 替代零散的 print()，同时挂载 StreamHandler（输出到控制台）
和 RotatingFileHandler（写入日志文件并在超过体积上限时自动轮转备份）
方便排查长时间运行时的翻页中断原因。
'''
def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """获取带有控制台输出 + 滚动文件存储的日志记录器。"""
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 防止重复调用时叠加多个 Handler 导致日志打印多遍
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 1. 控制台通道
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 2. 文件通道（单文件上限 5MB，最多保留 3 份历史备份）
    log_file = LOG_DIR / f"{name}.log"
    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger