"""登录/账号模块接口（UmsAdminController）"""
from api.api_client import MallAdminClient


class LoginApi:
    def __init__(self, client: MallAdminClient):
        self.c = client

    def login(self, username: str, password: str):
        return self.c.post("/admin/login", auth=False, json={"username": username, "password": password})

    def logout(self):
        return self.c.post("/admin/logout")

    def refresh_token(self):
        return self.c.get("/admin/refreshToken")

    def info(self):
        return self.c.get("/admin/info")

    def list_admins(self, keyword: str = "", page_num: int = 1, page_size: int = 10):
        return self.c.get("/admin/list", params={"keyword": keyword, "pageNum": page_num, "pageSize": page_size})

    def register(self, username: str, password: str, **extra):
        payload = {"username": username, "password": password, **extra}
        return self.c.post("/admin/register", json=payload)
