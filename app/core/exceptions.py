# -*- coding: utf-8 -*-
"""自定义异常体系：统一错误码。"""


class BizException(Exception):
    code = 500

    def __init__(self, msg="业务异常", code=None):
        self.msg = msg
        if code is not None:
            self.code = code
        super().__init__(msg)


class AuthException(BizException):
    code = 401

    def __init__(self, msg="未登录或 Token 已过期"):
        super().__init__(msg, self.code)


class ForbiddenException(BizException):
    code = 403

    def __init__(self, msg="权限不足，禁止访问"):
        super().__init__(msg, self.code)


class NotFoundException(BizException):
    code = 404

    def __init__(self, msg="资源不存在"):
        super().__init__(msg, self.code)


class QuotaException(BizException):
    code = 50005

    def __init__(self, msg="AI 配额已耗尽，请明日再试或升级会员"):
        super().__init__(msg, self.code)


class ModelCallException(BizException):
    code = 50001

    def __init__(self, msg="大模型调用异常或超时"):
        super().__init__(msg, self.code)


class MCPToolException(BizException):
    code = 50002

    def __init__(self, msg="MCP 工具调用失败"):
        super().__init__(msg, self.code)


class ParseDocException(BizException):
    code = 50003

    def __init__(self, msg="PDF 文档解析失败"):
        super().__init__(msg, self.code)


class FaissIndexException(BizException):
    code = 50004

    def __init__(self, msg="FAISS 向量索引异常，请联系管理员重建索引"):
        super().__init__(msg, self.code)
