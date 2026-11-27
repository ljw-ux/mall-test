"""mall-admin-web UI 自动化全局 fixture（PO 三层约定）"""
import glob
import os
import allure
import pytest
from dotenv import load_dotenv
from playwright.sync_api import expect

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

BASE_URL = os.getenv("BASE_URL", "http://localhost:5173")
ADMIN_USER = os.getenv("MALL_ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("MALL_ADMIN_PASS", "")

os.makedirs(os.path.join(os.path.dirname(__file__), "reports", "allure-results"), exist_ok=True)

expect.set_options(timeout=10_000)


@pytest.fixture(scope="session")
def base_url() -> str:
    return BASE_URL


@pytest.fixture(scope="session")
def admin_creds() -> dict:
    return {"username": ADMIN_USER, "password": ADMIN_PASS}


@pytest.fixture
def login_page(page, base_url):
    """返回已打开登录页的 LoginPage 实例"""
    from pages.login_page import LoginPage

    lp = LoginPage(page)
    lp.open()
    return lp


@pytest.fixture
def admin_page(page, base_url, login_page, admin_creds):
    """已登录后台的 page（每个用例独立登录，隔离状态）"""
    login_page.login(admin_creds["username"], admin_creds["password"])
    return page


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """记录 call 阶段失败状态（截图/录屏由 pytest-playwright 在 fixture teardown 时落盘）"""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        setattr(item, "mall_call_failed", report.failed)


@pytest.fixture(autouse=True)
def attach_failure_artifacts(request):
    """失败用例：把失败截图与录屏双证据挂到 Allure（在其页面 fixture teardown 之后执行）"""
    yield
    item = request.node
    if not getattr(item, "mall_call_failed", False):
        return
    reports_dir = os.path.join(os.path.dirname(__file__), "reports")
    key = (getattr(item, "originalname", None) or item.name).split("[")[0].replace("_", "-")
    folders = [
        d for d in glob.glob(os.path.join(reports_dir, "*"))
        if os.path.isdir(d) and key in os.path.basename(d)
    ]
    if not folders:
        return
    folder = max(folders, key=os.path.getmtime)
    for shot in glob.glob(os.path.join(folder, "*.png")):
        allure.attach.file(shot, name=f"{key}-failure", attachment_type=allure.attachment_type.PNG)
    for video in glob.glob(os.path.join(folder, "*.webm")):
        allure.attach.file(video, name=f"{key}-video", attachment_type=allure.attachment_type.WEBM)
