# -*- coding: utf-8 -*-
"""系统全部枚举常量：代码内使用常量，数据库存储数字。"""


class UserRole:
    COMMON_USER = 0       # 普通用户（买家/卖家）
    CUSTOMER_SERVICE = 1  # 平台客服
    ADMIN = 2             # 平台管理员


USER_ROLE_LABELS = {0: "普通用户", 1: "平台客服", 2: "管理员"}


class GoodsStatus:
    DRAFT = 0
    WAIT_PRE_AUDIT = 1
    WAIT_MANUAL_AUDIT = 2
    ON_SHELF = 3
    SOLD_OUT = 4
    OFF_SHELF = 5


GOODS_STATUS_LABELS = {
    0: "草稿", 1: "待AI预审", 2: "待人工审核",
    3: "已上架", 4: "已售出", 5: "已下架",
}


class AttachParseStatus:
    PENDING = 0   # 待解析
    RUNNING = 1   # 解析中
    SUCCESS = 2   # 解析成功
    FAILED = 3    # 解析失败


ATTACH_PARSE_LABELS = {0: "待解析", 1: "解析中", 2: "解析成功", 3: "解析失败"}


class AttachType:
    IMAGE = 0         # 图片
    MANUAL_PDF = 1    # 说明书 PDF
    WARRANTY_PDF = 2  # 保修 PDF
    OTHER_PDF = 3     # 其他 PDF


ATTACH_TYPE_LABELS = {0: "图片", 1: "说明书PDF", 2: "保修PDF", 3: "其他PDF"}


class MsgType:
    TEXT = 0
    IMAGE = 1


class OrderStatus:
    WAIT_PAY = 0      # 待付款
    WAIT_SEND = 1     # 待发货
    WAIT_RECEIVE = 2  # 待收货
    COMPLETED = 3     # 已完成
    REFUND_APPLY = 4  # 申请退款
    CLOSED = 5        # 已关闭


ORDER_STATUS_LABELS = {
    0: "待付款", 1: "待发货", 2: "待收货",
    3: "已完成", 4: "申请退款", 5: "已关闭",
}


class WorkOrderStatus:
    WAIT_HANDLE = 0  # 待处理
    PROCESSING = 1   # 处理中
    CLOSED = 2       # 已结案


WORKORDER_STATUS_LABELS = {0: "待处理", 1: "处理中", 2: "已结案"}


class SourceType:
    GOODS_ATTACH = 0  # 商品附件 PDF 切片
    RULE_DOC = 1      # 平台交易规则文档切片


class AiMode:
    """Agent 能力类型，对应 /agent/stream 的 ai_mode 参数。"""
    GEN_CONTENT = "gen_content"        # 商品文案生成
    ESTIMATE_PRICE = "estimate_price"  # 行情估价
    GUIDE_CHAT = "guide_chat"          # 导购问答
    DISPUTE_SUMMARY = "dispute_summary"  # 纠纷摘要
    AUTO = "auto"                      # 自动意图路由


AI_MODE_LABELS = {
    "gen_content": "商品文案生成",
    "estimate_price": "行情估价",
    "guide_chat": "导购问答",
    "dispute_summary": "纠纷摘要",
}

# 意图枚举（意图路由链）
INTENT_GEN_CONTENT = "INTENT_GEN_CONTENT"
INTENT_ESTIMATE_PRICE = "INTENT_ESTIMATE_PRICE"
INTENT_SHOP_GUIDE = "INTENT_SHOP_GUIDE"
INTENT_DISPUTE_SUMMARY = "INTENT_DISPUTE_SUMMARY"
INTENT_OTHER_REJECT = "INTENT_OTHER_REJECT"
