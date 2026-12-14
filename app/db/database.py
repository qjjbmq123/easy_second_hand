# -*- coding: utf-8 -*-
"""SQLite 访问层：每操作独立连接，线程安全（行锁）。含轻量迁移。"""
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from app import config

_lock = threading.RLock()
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _ensure_data_dir():
    Path(config.DATA_ROOT).mkdir(parents=True, exist_ok=True)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    config.FAISS_DIR.mkdir(parents=True, exist_ok=True)


def get_conn():
    _ensure_data_dir()
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def query_all(sql, params=()):
    with _lock:
        conn = get_conn()
        try:
            cur = conn.execute(sql, params)
            rows = cur.fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def query_one(sql, params=()):
    rows = query_all(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    with _lock:
        conn = get_conn()
        try:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def execute_many(sql, seq):
    with _lock:
        conn = get_conn()
        try:
            conn.executemany(sql, seq)
            conn.commit()
        finally:
            conn.close()


def _column_exists(table, column):
    rows = query_all('PRAGMA table_info("%s")' % table)
    return any(r["name"] == column for r in rows)


def _migrate():
    """兼容旧库：补表/补列 + 演示数据品牌型号回填（幂等）。"""
    # 新表（幂等）
    with _lock:
        conn = get_conn()
        try:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS user_favorite (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                goods_id INTEGER NOT NULL,
                create_time DATETIME DEFAULT (datetime('now','localtime')),
                UNIQUE(user_id, goods_id)
            );
            CREATE TABLE IF NOT EXISTS user_browse_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                goods_id INTEGER NOT NULL,
                create_time DATETIME DEFAULT (datetime('now','localtime'))
            );
            CREATE INDEX IF NOT EXISTS idx_fav_user ON user_favorite(user_id);
            CREATE INDEX IF NOT EXISTS idx_browse_user ON user_browse_log(user_id);
            CREATE TABLE IF NOT EXISTS app_version (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT NOT NULL,
                note TEXT,
                is_current INTEGER DEFAULT 0,
                create_time DATETIME DEFAULT (datetime('now','localtime'))
            );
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
            """)
            conn.commit()
        finally:
            conn.close()
    # 新列（幂等）
    for table, col, ddl in (
        ("goods", "view_count", "ALTER TABLE goods ADD COLUMN view_count INTEGER DEFAULT 0"),
        ("goods", "brand", "ALTER TABLE goods ADD COLUMN brand TEXT DEFAULT ''"),
        ("goods", "model", "ALTER TABLE goods ADD COLUMN model TEXT DEFAULT ''"),
        ("goods", "free_shipping", "ALTER TABLE goods ADD COLUMN free_shipping INTEGER DEFAULT 0"),
        ("goods", "condition_level", "ALTER TABLE goods ADD COLUMN condition_level INTEGER DEFAULT 0"),
        ("goods", "params_json", "ALTER TABLE goods ADD COLUMN params_json TEXT"),
        ("workorder", "goods_id", "ALTER TABLE workorder ADD COLUMN goods_id INTEGER"),
        ("chat_message", "is_read", "ALTER TABLE chat_message ADD COLUMN is_read INTEGER DEFAULT 0"),
        ("order", "refund_reason", 'ALTER TABLE "order" ADD COLUMN refund_reason TEXT'),
        ("order", "after_sale_type", 'ALTER TABLE "order" ADD COLUMN after_sale_type TEXT DEFAULT \'\''),
        ("user", "gender", "ALTER TABLE user ADD COLUMN gender INTEGER DEFAULT 0"),
        ("user", "birthday", "ALTER TABLE user ADD COLUMN birthday TEXT"),
        ("user", "email", "ALTER TABLE user ADD COLUMN email TEXT"),
        ("user", "phone", "ALTER TABLE user ADD COLUMN phone TEXT"),
        ("user", "shop_name", "ALTER TABLE user ADD COLUMN shop_name TEXT DEFAULT ''"),
        ("user", "merchant_status", "ALTER TABLE user ADD COLUMN merchant_status INTEGER DEFAULT 0"),
        ("user", "reset_requested", "ALTER TABLE user ADD COLUMN reset_requested INTEGER DEFAULT 0"),
        ("merchant_apply", "ai_verdict", "ALTER TABLE merchant_apply ADD COLUMN ai_verdict TEXT DEFAULT ''"),
        ("merchant_apply", "appeal_reason", "ALTER TABLE merchant_apply ADD COLUMN appeal_reason TEXT"),
        ("merchant_apply", "notify_admin", "ALTER TABLE merchant_apply ADD COLUMN notify_admin INTEGER DEFAULT 0"),
        ("user_address", "district", "ALTER TABLE user_address ADD COLUMN district TEXT DEFAULT ''"),
    ):
        if not _column_exists(table, col):
            execute(ddl)
    # 老地址补区镇（演示地址：福建省漳州市 → 芗城区）
    execute("UPDATE user_address SET district='芗城区' WHERE (district IS NULL OR district='')"
            " AND province='福建省' AND city='漳州市'")
    # 演示商品品牌/型号回填（仅当为空时）
    for brand, model, like in (
        ("Apple", "iPhone 13", "自用 iPhone 13%"),
        ("联想", "ThinkPad X1 Carbon", "ThinkPad X1 Carbon%"),
        ("索尼", "A6400", "索尼 A6400%"),
        ("小米", "扫地机器人 1S", "小米扫地机器人%"),
    ):
        execute("UPDATE goods SET brand=?, model=? WHERE (brand IS NULL OR brand='') AND title LIKE ?",
                (brand, model, like))
    # 演示商品包邮/成色等级回填（仅当 condition_level 为默认 0 时）
    for free_shipping, condition_level, like in (
        (1, 2, "自用 iPhone 13%"),
        (0, 2, "ThinkPad X1 Carbon%"),
        (1, 1, "索尼 A6400%"),
        (0, 3, "小米扫地机器人%"),
        (0, 2, "九成新电竞椅%"),
    ):
        execute("UPDATE goods SET free_shipping=?, condition_level=? WHERE condition_level=0 AND title LIKE ?",
                (free_shipping, condition_level, like))
    # 类目二级改名：二手手机->手机、二手笔记本->笔记本、平板电脑->平板
    for cid, name in ((2, "手机"), (3, "笔记本"), (4, "平板")):
        execute("UPDATE category SET name=? WHERE id=?", (name, cid))


def init_db():
    """执行建表 SQL 并做兼容旧库的字段迁移。"""
    _ensure_data_dir()
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with _lock:
        conn = get_conn()
        try:
            conn.executescript(sql)
            conn.commit()
        finally:
            conn.close()
    _migrate()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
