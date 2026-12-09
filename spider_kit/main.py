from core.config import get_env
from spiders.ershoufang_58 import Ershoufang58Spider


def main():
    spider = Ershoufang58Spider(
        city_code="hz",
        cookie=get_env("COOKIE_58"),
    )
    # 首次试跑 1~3 页，确认日志和 data/ershoufang_58_hz.csv 正常后再调大到 25
    spider.run(start_page=1, end_page=3)


if __name__ == "__main__":
    main()