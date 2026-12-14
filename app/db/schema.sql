PRAGMA foreign_keys=ON;

-- 1 用户表
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    nickname TEXT NOT NULL,
    avatar TEXT,
    gender INTEGER DEFAULT 0,
    birthday TEXT,
    email TEXT,
    phone TEXT,
    shop_name TEXT DEFAULT '',
    merchant_status INTEGER DEFAULT 0,
    reset_requested INTEGER DEFAULT 0,
    role INTEGER NOT NULL DEFAULT 0,
    login_fail_cnt INTEGER DEFAULT 0,
    lock_until DATETIME,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 2 用户 AI 配额表
CREATE TABLE IF NOT EXISTS user_quota (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    gen_content_count INTEGER DEFAULT 0,
    estimate_count INTEGER DEFAULT 0,
    update_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 3 商品类目表
CREATE TABLE IF NOT EXISTS category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER DEFAULT 0,
    sort INTEGER DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 4 商品主表
CREATE TABLE IF NOT EXISTS goods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    title TEXT,
    price REAL NOT NULL,
    condition_desc TEXT,
    trade_type INTEGER NOT NULL DEFAULT 0,
    description TEXT,
    status INTEGER NOT NULL DEFAULT 0,
    ai_risk_tag TEXT DEFAULT '',
    audit_reject_reason TEXT,
    view_count INTEGER DEFAULT 0,
    brand TEXT DEFAULT '',
    model TEXT DEFAULT '',
    free_shipping INTEGER DEFAULT 0,
    condition_level INTEGER DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 5 商品附件表
CREATE TABLE IF NOT EXISTS goods_attachment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    goods_id INTEGER NOT NULL,
    attach_type INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    parse_status INTEGER NOT NULL DEFAULT 0,
    parse_result_json TEXT,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 6 知识库切片元数据表（FAISS 只存向量，文本/页码/来源全在此表）
CREATE TABLE IF NOT EXISTS kb_slice (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type INTEGER NOT NULL,
    source_id INTEGER NOT NULL,
    page_no INTEGER,
    content TEXT NOT NULL,
    faiss_index_pos INTEGER NOT NULL,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 7 聊天消息表
CREATE TABLE IF NOT EXISTS chat_message (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_uid INTEGER NOT NULL,
    to_uid INTEGER NOT NULL,
    msg_type INTEGER NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    risk_flag INTEGER DEFAULT 0,
    risk_tags TEXT DEFAULT '',
    is_read INTEGER DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 8 订单主表
CREATE TABLE IF NOT EXISTS "order" (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    buyer_id INTEGER NOT NULL,
    seller_id INTEGER NOT NULL,
    goods_id INTEGER NOT NULL,
    order_no TEXT NOT NULL UNIQUE,
    pay_price REAL NOT NULL,
    status INTEGER NOT NULL DEFAULT 0,
    address_json TEXT NOT NULL,
    refund_reason TEXT,
    after_sale_type TEXT DEFAULT '',
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 9 纠纷工单主表
CREATE TABLE IF NOT EXISTS workorder (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    order_id INTEGER,
    goods_id INTEGER,
    description TEXT NOT NULL,
    ai_summary TEXT,
    status INTEGER NOT NULL DEFAULT 0,
    close_result TEXT,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 10 工单举证附件表
CREATE TABLE IF NOT EXISTS workorder_attachment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workorder_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 11 Agent 会话表
CREATE TABLE IF NOT EXISTS agent_session (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    message_json TEXT NOT NULL,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 12 MCP 工具调用日志表
CREATE TABLE IF NOT EXISTS mcp_call_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    caller_user_id INTEGER NOT NULL,
    param_summary TEXT,
    cost_ms INTEGER NOT NULL,
    status INTEGER NOT NULL DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 13 AI 大模型调用日志表
CREATE TABLE IF NOT EXISTS ai_call_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    chain_name TEXT NOT NULL,
    model_name TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    status INTEGER NOT NULL DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 14 系统业务配置表（密钥不入库）
CREATE TABLE IF NOT EXISTS system_config (
    cfg_key TEXT PRIMARY KEY,
    cfg_value TEXT NOT NULL
);

-- 15 审计操作日志表
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    operate_type TEXT NOT NULL,
    ip TEXT,
    content TEXT,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 16 收货地址表（补充：接口文档 /user/address 与 order.create 依赖，原数据模型缺失）
CREATE TABLE IF NOT EXISTS user_address (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    receiver_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    province TEXT,
    city TEXT,
    district TEXT DEFAULT '',
    detail TEXT NOT NULL,
    is_default BOOLEAN DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime')),
    is_deleted BOOLEAN DEFAULT 0
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_username ON user(username);
CREATE INDEX IF NOT EXISTS idx_user_status ON goods(user_id, status);
CREATE INDEX IF NOT EXISTS idx_source ON kb_slice(source_type, source_id);
CREATE INDEX IF NOT EXISTS idx_from_to ON chat_message(from_uid, to_uid);
CREATE INDEX IF NOT EXISTS idx_buyer_seller ON "order"(buyer_id, seller_id);
CREATE INDEX IF NOT EXISTS idx_wo_user_status ON workorder(user_id, status);
CREATE INDEX IF NOT EXISTS idx_trace_mcp ON mcp_call_log(trace_id);
CREATE INDEX IF NOT EXISTS idx_trace_ai ON ai_call_log(trace_id);
CREATE INDEX IF NOT EXISTS idx_addr_user ON user_address(user_id);

-- 17 商品收藏表
CREATE TABLE IF NOT EXISTS user_favorite (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    goods_id INTEGER NOT NULL,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    UNIQUE(user_id, goods_id)
);

-- 18 用户浏览记录表
CREATE TABLE IF NOT EXISTS user_browse_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    goods_id INTEGER NOT NULL,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_fav_user ON user_favorite(user_id);
CREATE INDEX IF NOT EXISTS idx_browse_user ON user_browse_log(user_id, create_time);

-- 20 商户入驻申请表（材料 + AI 粗审结果 + 状态机）
CREATE TABLE IF NOT EXISTS merchant_apply (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    shop_name TEXT NOT NULL,
    status INTEGER DEFAULT 0,
    materials_json TEXT,
    ai_review_json TEXT,
    ai_verdict TEXT DEFAULT '',
    reject_reason TEXT,
    appeal_reason TEXT,
    notify_admin INTEGER DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 19 系统版本表
CREATE TABLE IF NOT EXISTS app_version (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    note TEXT,
    is_current INTEGER DEFAULT 0,
    create_time DATETIME DEFAULT (datetime('now','localtime'))
);

-- 20 账号级 AI 接入配置表（各账号 API Key / 模型相互独立）
CREATE TABLE IF NOT EXISTS user_ai_config (
    user_id INTEGER PRIMARY KEY,
    provider TEXT DEFAULT 'dashscope',
    api_key TEXT DEFAULT '',
    base_url TEXT DEFAULT '',
    model TEXT DEFAULT '',
    enabled INTEGER DEFAULT 1,
    create_time DATETIME DEFAULT (datetime('now','localtime')),
    update_time DATETIME DEFAULT (datetime('now','localtime'))
);
