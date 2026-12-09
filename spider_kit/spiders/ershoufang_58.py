import re
from typing import Dict, List, Tuple
from core.base_spider import BaseSpider


class Ershoufang58Spider(BaseSpider):
    name = "ershoufang_58_hz"
    engine = "requests"  # 如果换到智联等强指纹站点，改成 "curl_cffi" 即可
    sleep_range = (3.0, 6.0)
    fields = ["标题", "户型结构", "面积", "朝向", "楼层", "建造年份", "小区", "地址", "页码"]

    def __init__(self, city_code: str = "hz", **kwargs):
        self.city_code = city_code
        self.name = f"ershoufang_58_{city_code}"
        super().__init__(**kwargs)

    def build_url(self, page: int) -> str:
        if page == 1:
            return f"https://{self.city_code}.58.com/ershoufang/"
        return f"https://{self.city_code}.58.com/ershoufang/p{page}/"

    def get_dedup_key(self, item: Dict) -> Tuple:
        """按 标题 + 小区 + 面积 + 楼层 去重（不依赖页码，防止翻页串位重复）。"""
        return (
            str(item.get("标题") or ""),
            str(item.get("小区") or ""),
            str(item.get("面积") or ""),
            str(item.get("楼层") or ""),
        )

    def parse_page(self, response, page: int) -> List[Dict]:
        tree = self.to_xpath_tree(response.text)
        if tree is None:
            return []

        cards = tree.xpath("//div[@tongji_tag='fcpc_ersflist_gzcount']")
        results = []

        for card in cards:
            title_list = card.xpath(".//h3/text()")
            title = title_list[0].strip() if title_list else "暂无"

            layout_parts = card.xpath(
                ".//p[contains(@class, 'property-content-info-attribute')]/span/text()"
            )
            layout = "".join(p.strip() for p in layout_parts if p.strip()) or "暂无"

            attr_texts = card.xpath(
                ".//div[@class='property-content-info']/p[@class='property-content-info-text']/text()"
            )
            area = orientation = floor = build_year = "暂无"
            for raw in attr_texts:
                text = raw.strip()
                if not text:
                    continue
                if "㎡" in text or "平" in text:
                    m = re.search(r"\d+(?:\.\d+)?", text)
                    area = m.group() if m else text
                elif "层" in text:
                    floor = text
                elif "年" in text:
                    build_year = text
                elif any(d in text for d in ("东", "南", "西", "北")):
                    orientation = text

            comm_list = card.xpath(".//p[@class='property-content-info-comm-name']/text()")
            community = comm_list[0].strip() if comm_list else "暂无"

            addr_parts = card.xpath(".//p[@class='property-content-info-comm-address']/span/text()")
            address = "-".join(p.strip() for p in addr_parts if p.strip()) or "暂无"

            results.append({
                "标题": title,
                "户型结构": layout,
                "面积": area,
                "朝向": orientation,
                "楼层": floor,
                "建造年份": build_year,
                "小区": community,
                "地址": address,
                "页码": page,
            })

        return results