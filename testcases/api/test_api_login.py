"""登录与鉴权接口用例（API-LOGIN-001~007 / API-AUTH-001~007）"""
import allure
import pytest

from api.api_client import MallAdminClient, assert_common
from api.interfaces.login_api import LoginApi
from utils.db import db_query


def _new_logged_in_client() -> tuple[MallAdminClient, LoginApi]:
    """独立客户端（避免污染 session 级共享 client 的 token 状态）"""
    c = MallAdminClient()
    c.login()
    return c, LoginApi(c)


@allure.epic("mall-admin 接口自动化")
@allure.feature("登录鉴权")
class TestLogin:

    @allure.title("API-LOGIN-001 正确账号密码登录成功返回token")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_login_ok(self):
        c = MallAdminClient()
        resp = c.post("/admin/login", auth=False, json={"username": c.username, "password": c.password})
        body = assert_common(resp)
        data = body["data"]
        assert data["token"], "data.token 应非空"
        assert data["tokenHead"] == "Bearer ", "tokenHead 应为 Bearer 前缀"

    @allure.title("API-LOGIN-002 错误密码登录提示「密码不正确」")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_login_wrong_password(self):
        c, la = _new_logged_in_client()
        resp = la.login(c.username, "wrong_pass_123")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] == 500
        assert body["message"] == "密码不正确"
        allure.attach(body["message"], name="响应message（BUG-2025-003 证据：直接泄露密码校验结果）",
                      attachment_type=allure.attachment_type.TEXT)

    @allure.title("API-LOGIN-003 用户不存在与错误密码提示对比（防用户枚举）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_login_user_not_exist_consistency(self):
        c, la = _new_logged_in_client()
        not_exist = la.login("user_not_exist_01", "test123").json()
        wrong_pass = la.login(c.username, "wrong_pass_123").json()
        allure.attach(
            f"用户不存在: code={not_exist['code']} message={not_exist['message']}\n"
            f"错误密码  : code={wrong_pass['code']} message={wrong_pass['message']}",
            name="两场景响应对比", attachment_type=allure.attachment_type.TEXT)
        # 期望：两场景响应一致以防枚举；实际不一致 → BUG-2025-003 证据（已知缺陷，标记预期失败）
        if (not_exist["code"], not_exist["message"]) != (wrong_pass["code"], wrong_pass["message"]):
            pytest.xfail("BUG-2025-003：状态码与文案双重区分账号存在性（可枚举），未修复前预期失败")

    @allure.title("API-LOGIN-004 用户名为空登录")
    def test_login_empty_username(self):
        c, la = _new_logged_in_client()
        resp = la.login("", "macro123")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] != 200
        assert not (body.get("data") or {}).get("token")

    @allure.title("API-LOGIN-005 密码为空登录")
    def test_login_empty_password(self):
        c, la = _new_logged_in_client()
        resp = la.login("admin", "")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] != 200
        assert not (body.get("data") or {}).get("token")

    @allure.title("API-LOGIN-006 超长用户名登录服务不崩溃")
    def test_login_long_username(self):
        c, la = _new_logged_in_client()
        resp = la.login("a" * 300, "test123")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] != 200

    @allure.title("API-LOGIN-007 SQL注入样式用户名登录失败")
    def test_login_sql_injection(self):
        c, la = _new_logged_in_client()
        resp = la.login("' or 1=1 --", "anything")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] != 200


@allure.epic("mall-admin 接口自动化")
@allure.feature("登录鉴权")
class TestAuth:

    @allure.title("API-AUTH-001 未携带Authorization访问受保护接口")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_no_auth_header(self):
        c = MallAdminClient()
        resp = c.get("/admin/info", auth=False)
        body = assert_common(resp, code=401)
        assert "暂未登录" in body["message"] or "token" in body["message"]

    @allure.title("API-AUTH-002 伪造token访问受保护接口")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_forged_token(self):
        c = MallAdminClient()
        c.set_token("fake-token-abc-123")
        resp = c.get("/admin/info")
        assert_common(resp, code=401)

    @allure.title("API-AUTH-003 refreshToken返回可用新token")
    def test_refresh_token(self):
        c, la = _new_logged_in_client()
        body = assert_common(la.refresh_token())
        data = body["data"]
        assert isinstance(data, dict) and data.get("token"), "data 应为 {tokenHead, token} 结构"
        assert data.get("tokenHead") == "Bearer "
        c.set_token(data["token"])
        body2 = assert_common(c.get("/admin/info"))
        assert body2["data"]["username"] == "admin"

    @allure.title("API-AUTH-004 logout后原token失效验证")
    def test_logout_invalidates_token(self):
        c, la = _new_logged_in_client()
        assert_common(la.logout())
        resp = c.get("/admin/info")
        code = resp.json().get("code")
        if code == 200:
            pytest.xfail("安全观察项：logout 后原 token 仍可访问（JWT 无状态无失效机制），已记录待评估")
        assert code == 401

    @allure.title("API-AUTH-005 获取当前登录用户信息")
    def test_admin_info(self, client, login_api):
        body = assert_common(login_api.info())
        assert body["data"]["username"] == "admin"
        assert "超级管理员" in body["data"]["roles"]

    @allure.title("API-AUTH-006 分页查询后台用户列表")
    def test_admin_list(self, login_api):
        body = assert_common(login_api.list_admins(keyword="admin"))
        assert body["data"]["total"] > 0
        usernames = [item["username"] for item in body["data"]["list"]]
        db_total = db_query(
            "SELECT COUNT(*) FROM mall.ums_admin WHERE username LIKE %s OR nick_name LIKE %s",
            ("%admin%", "%admin%"),
        )[0][0]
        assert body["data"]["total"] == db_total, f"接口 total={body['data']['total']} 应与 DB={db_total} 一致"

    @allure.title("API-AUTH-007 重名用户注册失败")
    def test_register_duplicate(self, login_api):
        resp = login_api.register("admin", "test123456")
        body = resp.json()
        assert resp.status_code == 200
        assert body["code"] != 200
