# -*- coding: utf-8 -*-
"""品牌/型号目录：类目 -> 品牌 -> 型号列表（发布页三级联动下拉用）。"""

CATALOG = {
    2: {  # 二手手机
        "Apple": ["iPhone 15", "iPhone 14", "iPhone 13", "iPhone 12", "iPhone 11", "iPhone SE"],
        "华为": ["Mate 60", "Mate 50", "P60", "P50", "nova 12"],
        "小米": ["小米14", "小米13", "Redmi K70", "Redmi Note 13"],
        "OPPO": ["Find X7", "Reno 11", "K11"],
        "vivo": ["X100", "S18", "iQOO 12"],
        "三星": ["Galaxy S24", "Galaxy S23", "Galaxy Z Flip5"],
        "荣耀": ["Magic 6", "90 GT", "X50"],
    },
    3: {  # 二手笔记本
        "Apple": ["MacBook Pro 14", "MacBook Air 13", "MacBook Pro 16"],
        "联想": ["ThinkPad X1 Carbon", "ThinkPad T14", "小新 Pro 14", "拯救者 Y9000P"],
        "华为": ["MateBook X Pro", "MateBook 14", "MateBook D 16"],
        "戴尔": ["XPS 13", "XPS 15", "灵越 14"],
        "惠普": ["暗影精灵 9", "战66", "星Book Pro 14"],
        "华硕": ["天选 5 Pro", "灵耀 14", "ROG 魔霸"],
        "小米": ["RedmiBook Pro 14", "小米笔记本 Pro"],
    },
    4: {  # 平板电脑
        "Apple": ["iPad Pro", "iPad Air", "iPad mini", "iPad 10"],
        "华为": ["MatePad Pro", "MatePad 11", "MatePad Air"],
        "小米": ["小米平板 6 Pro", "小米平板 6"],
        "联想": ["小新 Pad Pro", "拯救者 Y700"],
        "三星": ["Galaxy Tab S9", "Galaxy Tab A9"],
    },
    5: {  # 摄影摄像
        "索尼": ["A7M4", "A6400", "A6000", "ZV-E10"],
        "佳能": ["EOS R6", "EOS R50", "EOS 5D4", "EOS 200D"],
        "尼康": ["Z5", "Z6 II", "D750", "D850"],
        "富士": ["X-T5", "X-S10", "X100V"],
        "大疆": ["Mini 4 Pro", "Air 3", "Pocket 3"],
    },
    7: {  # 厨房电器
        "美的": ["电饭煲", "微波炉", "电磁炉"],
        "九阳": ["破壁机", "豆浆机"],
        "苏泊尔": ["电压力锅", "炒锅"],
        "格兰仕": ["微波炉", "烤箱"],
    },
    8: {  # 生活电器
        "小米": ["扫地机器人 1S", "扫地机器人 2", "空气净化器", "加湿器"],
        "美的": ["空调", "洗衣机", "冰箱"],
        "海尔": ["洗衣机", "冰箱", "热水器"],
        "戴森": ["吸尘器 V11", "吸尘器 V12"],
        "飞利浦": ["电动牙刷", "剃须刀"],
    },
}


def brands_of(category_id):
    return list(CATALOG.get(int(category_id or 0), {}).keys())


def models_of(category_id, brand):
    return list(CATALOG.get(int(category_id or 0), {}).get(brand or "", []))
