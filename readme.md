# 悠闲二手流转平台（EasySecondHand）

AI 增强的二手物品流转工作台：后端 **FastAPI + SQLite**，前端 **HTML + CSS + jQuery**（无构建链），智能体基于**链式条件分支**实现（复刻 LangChain LCEL / RunnableBranch 语义，不使用 LangGraph）。内置**模拟 AI 模式**，无需任何 API Key 即可全流程运行与演示；配置密钥后自动切换真实大模型。

## 一、功能总览

| 模块 | 说明 |
| --- | --- |
| 用户账号权限 | JWT 登录、注册、RBAC 三角色（普通用户 / 客服 / 管理员）、登录失败锁定 |
| 商品管理 | 草稿、AI 预审、人工审核、上架、下架、售出全生命周期；图片 + PDF 附件 |
| 知识库 & 向量库 | PDF 解析（MinerU→pypdf 兜底）、文本切片、FAISS 向量检索（缺失自动降级纯 Python）、原子重建 |
| 智能体 | 意图路由 + 4 条业务链：商品文案生成 / 行情估价 / 导购问答 / 纠纷摘要（SSE 流式） |
| 私聊 & 风控 | 一对一聊天、脱离平台交易话术识别（仅标记不拦截）、AI 聊天话术辅助 |
| 订单交易 | 下单、状态流转、收货地址、退款申请（MVP 不做资金托管） |
| 纠纷工单 | 提交举报/举证、AI 摘要（仅客服可见）、人工结案 |
| MCP 工具层 | 7 个工具（向量检索/PDF解析/行情检索/风险检测/举证解析/规则检索/用量统计），独立于业务 |
| 统计配置 | 系统配置、密钥连通性测试、AI 配额、调用日志、审计日志 |
| 前端 | C 端商城页 + 火山方舟风格运营控制台（顶部导航/左侧折叠菜单/主区/右侧参数面板） |

## 二、技术栈

- 后端：Python 3.10+ / FastAPI / Uvicorn / SQLite / PyJWT / bcrypt
- 前端：HTML5 / CSS3 / jQuery / EventSource(SSE)
- AI：模拟模式（离线规则+模板）｜真实模式（DashScope 通义 / Ollama，OpenAI 兼容直连）
- 向量：FAISS-CPU（可选）｜哈希向量 + 纯 Python 检索（默认离线可用）
- 文档解析：MinerU（可选，需 Token）→ pypdf 兜底
- 联网行情：Tavily（可选）

> 说明：文档附录 A 中的 LangChain 生态依赖已放入 `requirements-full.txt`。为规避版本冲突并保证「无密钥即可跑」，默认实现直接复刻 LangChain 链式路由语义并直连大模型接口；如需严格使用 LangChain SDK，可在 `app/ai/llm.py` 与 `app/ai/chains.py` 中替换调用层。

## 三、快速开始（模拟 AI 模式，无需密钥）

```bash
cd easy_second_hand
python -m venv .venv
.venv\Scripts\activate            # Windows
python -m pip install -r requirements.txt
python run.py
```

浏览器访问：

- C 端商城：<http://127.0.0.1:8000/>
- 运营控制台：<http://127.0.0.1:8000/admin>
- 登录页：<http://127.0.0.1:8000/login>

> 也可直接双击 `start.bat`。首次启动自动建库并写入种子数据。

### 演示账号（密码均为 `p@ssw0rd`）

| 账号 | 角色 | 用途 |
| --- | --- | --- |
| admin | 管理员 | 全部权限（审核、工单、向量库、系统配置） |
| service | 客服 | 商品审核、工单处理（不能改系统配置） |
| demo | 普通用户 | 买家（浏览、下单、聊天） |
| seller | 普通用户 | 卖家（已内置演示商品） |

### 演示动线

1. 用 `demo` 登录 C 端 → 搜索「笔记本」→ 打开详情 → **AI 行情估价**（离线模拟）。
2. 详情页「联系卖家」→ 与 `seller` 聊天，发送「加微信转账」可看到**风控标记**。
3. 「发布」填写描述 → **AI 生成文案** → **提交发布**（后台异步解析 + AI 预审）。
4. 用 `admin` 登录控制台 → 商品审核（通过/拒绝）→ 工单处理（AI 摘要/结案）→ Agent 调试面板（SSE 流式）→ 向量库管理。

## 四、切换真实大模型

编辑 `.env`：

```ini
AI_MODE=real
LLM_PROVIDER=dashscope        # 或 ollama
DASHSCOPE_API_KEY=sk-xxx
DASHSCOPE_MODEL=qwen-plus
DASHSCOPE_EMBED_MODEL=text-embedding-v2
TAVILY_API_KEY=tvly-xxx       # 可选，联网行情
MINERU_TOKEN=xxx              # 可选，结构化 PDF 解析
```

- DashScope：使用 OpenAI 兼容端点 `https://dashscope.aliyuncs.com/compatible-mode/v1`，无需额外 SDK。
- Ollama：本机启动 `ollama serve` 后设置 `OLLAMA_BASE_URL` 与 `OLLAMA_MODEL`。
- 密钥永不入库，仅存 `.env`；控制台「系统模型配置」页可一键连通性测试。

## 五、可选增强依赖

```bash
pip install faiss-cpu          # FAISS 向量索引加速（不装则纯 Python 检索，功能等价）
pip install mineru-open-sdk    # MinerU 结构化 PDF 解析（不装则 pypdf 兜底）
pip install fastmcp            # 可选独立 MCP 服务：python -m app.mcp_servers.server
pip install -r requirements-full.txt   # 完整依赖（含 LangChain 生态）
```

## 六、项目结构

```
easy_second_hand/
├── run.py                 # 启动入口
├── .env                   # 环境配置（密钥不入库）
├── requirements.txt       # 最小依赖（模拟模式即可跑）
├── requirements-full.txt  # 完整依赖
├── app/
│   ├── main.py            # FastAPI 入口、路由注册、异常处理、静态挂载
│   ├── config.py          # 配置
│   ├── core/              # 鉴权、异常、统一响应、风控关键词
│   ├── db/                # SQLite 访问层、schema.sql、种子数据
│   ├── models/            # 枚举常量
│   ├── services/          # 领域服务（用户/商品/知识库/聊天/订单/工单/配额/配置/审计）
│   ├── ai/                # 智能体编排：chains(链)、llm(模型网关)、embeddings、vector_store、mock_ai、tools
│   ├── mcp_servers/       # MCP 工具实现 + 可选 FastMCP 服务
│   ├── api/               # 全部 REST/SSE 路由
│   └── utils/             # 文件上传工具
├── static/                # 前端（index.html C端 / admin.html 控制台 / login.html）
└── data/                  # 运行时数据（SQLite / 上传附件 / FAISS 索引）

> 数据库 16 张表的字段说明见根目录《数据库表清单.md》；建表 DDL 见 `app/db/schema.sql`。
```

## 七、接口一览（前缀 `/api/v1`）

统一返回 `{code, msg, data, trace_id}`；错误码 0/400/401/403/404/50001/50002/50003/50004/50005/500。核心：

- `POST /auth/login`、`POST /auth/register`、`POST /auth/logout`
- `GET|PUT /user/info`、`GET|POST /user/address`、`PUT|DELETE /user/address/{id}`、`GET /user/quota`
- `GET /category/list`
- `POST /goods/draft`、`POST /goods/submit`、`GET /goods/list`、`GET /goods/detail/{id}`、`PUT /goods/off_shelf/{id}`、`GET /goods/mine`
- `GET /admin/goods/list`、`POST /admin/goods/audit/{id}`
- `GET /admin/kb/index/status`、`POST /admin/kb/rebuild_index`
- `POST /chat/send`、`GET /chat/history`、`POST /chat/ai_assist`
- `POST /order/create`、`GET /order/list`、`PUT /order/status/{id}`、`POST /order/refund/apply`
- `POST /workorder/submit`、`GET /workorder/my`、`GET /admin/workorder/list`、`POST /admin/workorder/summary/{id}`、`POST /admin/workorder/close/{id}`
- `GET /agent/stream`（SSE，事件：meta/thinking/tool_result/delta/done/error）
- `GET|PUT /admin/system/config`、`POST /admin/system/test_conn`
- `GET /admin/user/list`、`PUT /admin/user/role/{id}`、`GET /admin/usage/log`、`GET /admin/stats`

## 八、关键设计说明

1. **AI 辅助不决策**：估价、文案、摘要、风险标记均仅供参考；违禁/高风险商品必须人工审核，工单必须人工结案。
2. **可降级**：模型/联网/FAISS/MinerU 任一缺失，系统均自动降级，浏览/聊天/下单基础业务不受影响。
3. **配额隔离**：AI 配额耗尽只阻断文案生成与估价，不影响基础业务。
4. **数据层**：15 张业务表（文档规格）+ 1 张补充表 `user_address`（订单 address_id 依赖，文档原数据模型缺失）。`order` 为保留字，建表与查询均用 `"order"` 引用。
5. **向量映射**：FAISS 只存 float32 向量，文本/页码/来源全部在 `kb_slice`；向量下标 = `kb_slice.faiss_index_pos`。
6. **备份**：每日备份 `data/` 目录（含 app.db、upload、faiss），SQLite 与 FAISS 索引必须成套恢复。

## 九、常见问题

- **前端 jquery 加载慢/离线**：`login/index/admin.html` 先走 CDN，失败自动回退 `/static/js/jquery.min.js`；离线部署请下载 jquery.min.js 放入该目录。
- **SSE 走 Nginx 反代**：需 `proxy_read_timeout 120s;`、`proxy_buffering off;`。
- **时间显示**：统一使用服务器本地时间。
