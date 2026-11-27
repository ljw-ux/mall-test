"""mall-admin API 客户端：统一鉴权（Authorization: Bearer <token>）+ 通用断言助手"""
import os

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
ADMIN_USER = os.getenv("MALL_ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("MALL_ADMIN_PASS", "macro123")

# mall 统一响应 code（CommonResult）：200 成功 / 401 未登录或 token 失效 / 403 无权限
OK = 200
UNAUTHORIZED = 401
FORBIDDEN = 403


class MallAdminClient:
    """带自动登录的接口客户端。

    - request(auth=True) 自动附带 Authorization 头，无 token 时先登录
    - auth=False 用于未授权/鉴权反例场景
    - set_token/clear_token 用于伪造、过期 token 等自定义鉴权场景
    """

    def __init__(self, base_url: str = API_BASE_URL, username: str = ADMIN_USER, password: str = ADMIN_PASS):
        self.base = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.token: str | None = None

    # ---- 基础请求 ----
    def request(self, method: str, path: str, *, auth: bool = True, **kwargs) -> requests.Response:
        headers = kwargs.pop("headers", {})
        if auth:
            if self.token is None:
                self.login()
            headers["Authorization"] = f"Bearer {self.token}"
        kwargs.setdefault("timeout", 15)
        return self.session.request(method, self.base + path, headers=headers, **kwargs)

    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.request("POST", path, **kwargs)

    # ---- 鉴权管理 ----
    def login(self, username: str | None = None, password: str | None = None) -> requests.Response:
        """登录并缓存 token；显式传参可测登录反例（不覆盖已缓存 token 时用 try_login）"""
        payload = {"username": username or self.username, "password": password or self.password}
        resp = self.post("/admin/login", auth=False, json=payload)
        body = resp.json()
        if body.get("code") == OK:
            self.token = body["data"]["token"]
        return resp

    def set_token(self, token: str | None):
        self.token = token


def assert_common(resp: requests.Response, *, status: int = 200, code: int = OK) -> dict:
    """HTTP 状态码 + mall CommonResult 业务码双重断言，返回 body（含 data）"""
    assert resp.status_code == status, f"HTTP {resp.status_code}: {resp.text[:200]}"
    body = resp.json()
    assert body.get("code") == code, f"业务码 {body.get('code')} != {code}: {body.get('message')}"
    return body
