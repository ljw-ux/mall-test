"""登录模块用例（对应用例 LOGIN-001 ~ LOGIN-010）"""
import allure
import pytest
from playwright.sync_api import expect

from pages.login_page import LoginPage


@allure.epic("mall-admin-web")
@allure.feature("登录模块")
class TestLogin:

    @allure.title("LOGIN-001 正确账号密码登录成功")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_login_success(self, login_page, admin_creds):
        login_page.login(admin_creds["username"], admin_creds["password"])
        login_page.expect_login_success()

    @allure.title("LOGIN-002 用户名2位提示请输入正确的用户名")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_username_too_short(self, login_page):
        login_page.login("ab", "123456")
        assert "请输入正确的用户名" in login_page.username_error()

    @allure.title("LOGIN-004 密码2位提示密码不能小于3位")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_password_too_short(self, login_page):
        login_page.login("admin", "12")
        assert "密码不能小于3位" in login_page.password_error()

    @allure.title("LOGIN-008 用户名密码为空登录被前端校验拦截")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_empty_credentials(self, login_page):
        login_page.login("", "")
        assert "请输入正确的用户名" in login_page.username_error()

    @allure.title("LOGIN-003/005 用户名与密码3位边界通过前端校验，后端拒绝")
    @allure.severity(allure.severity_level.NORMAL)
    def test_boundary_3_chars_rejected_by_backend(self, login_page):
        login_page.login("abc", "123")
        msg = login_page.toast_message()
        allure.attach(msg, name="边界用例后端提示", attachment_type=allure.attachment_type.TEXT)
        assert "/#/login" in login_page.page.url

    @allure.title("LOGIN-006 错误密码登录失败有全局提示")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_wrong_password(self, login_page):
        login_page.login("admin", "macro999")
        msg = login_page.toast_message()
        # 该版本后端对密码错误返回「密码不正确」（缺陷候选：提示粒度过细，存在用户枚举风险）
        assert "密码不正确" in msg
        assert "/#/login" in login_page.page.url

    @allure.title("LOGIN-007 不存在用户登录失败")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_unknown_user(self, login_page):
        login_page.login("tester999", "macro123")
        msg = login_page.toast_message()
        allure.attach(msg, name="不存在用户后端提示", attachment_type=allure.attachment_type.TEXT)
        assert "/#/login" in login_page.page.url

    @allure.title("LOGIN-009 密码框回车提交登录")
    @allure.severity(allure.severity_level.NORMAL)
    def test_login_with_enter_key(self, login_page, admin_creds):
        login_page.login(admin_creds["username"], admin_creds["password"], press_enter=True)
        login_page.expect_login_success()

    @allure.title("LOGIN-010 退出登录后重新登录")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_logout_then_login(self, admin_page, admin_creds):
        admin_page.locator(".avatar-wrapper").click()
        admin_page.locator(".user-dropdown").get_by_text("退出", exact=True).click()
        admin_page.wait_for_url(lambda url: "/#/login" in url, timeout=10_000)
        lp = LoginPage(admin_page)
        lp.login(admin_creds["username"], admin_creds["password"])
        lp.expect_login_success()
