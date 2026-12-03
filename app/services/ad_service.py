# -*- coding: utf-8 -*-
"""侧边广告位服务：从 static/img/ads 目录读取广告图片与配置。"""
import json

from app import config

ADS_DIR = config.BASE_DIR / "static" / "img" / "ads"
ALLOWED_EXT = (".jpg", ".jpeg", ".png", ".gif", ".svg")


def get_ads():
    """返回广告列表 [{image, title, link}]。图片直接放目录即可，无需重启后端。"""
    if not ADS_DIR.exists():
        return []
    cfg = {}
    cfg_path = ADS_DIR / "ads.json"
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            for a in data:
                if isinstance(a, dict) and a.get("image"):
                    cfg[a["image"]] = a
        except Exception:
            cfg = {}
    ads = []
    for f in sorted(ADS_DIR.iterdir()):
        if f.is_file() and f.suffix.lower() in ALLOWED_EXT:
            item = cfg.get(f.name, {})
            ads.append({
                "image": "/static/img/ads/" + f.name,
                "title": item.get("title", ""),
                "link": item.get("link", ""),
            })
    return ads
