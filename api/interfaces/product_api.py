"""商品模块接口（PmsProduct / PmsBrand）"""
from __future__ import annotations

from api.api_client import MallAdminClient


class ProductApi:
    def __init__(self, client: MallAdminClient):
        self.c = client

    # ---- 商品 ----
    def list(self, *, page_num: int = 1, page_size: int = 10, **filters):
        """filters: keyword / productSn / brandId / productCategoryId / publishStatus / verifyStatus"""
        params = {"pageNum": page_num, "pageSize": page_size, **filters}
        return self.c.get("/product/list", params=params)

    def simple_list(self, keyword: str):
        return self.c.get("/product/simpleList", params={"keyword": keyword})

    def update_info(self, product_id: int):
        return self.c.get(f"/product/updateInfo/{product_id}")

    def update_publish_status(self, ids: list[int], publish_status: int):
        return self.c.post(
            "/product/update/publishStatus",
            params={"ids": ",".join(map(str, ids)), "publishStatus": publish_status},
        )

    # ---- 品牌 ----
    def brand_list(self, *, keyword: str = "", page_num: int = 1, page_size: int = 10):
        return self.c.get("/brand/list", params={"keyword": keyword, "pageNum": page_num, "pageSize": page_size})

    def brand_list_all(self):
        return self.c.get("/brand/listAll")

    def brand_detail(self, brand_id: int):
        return self.c.get(f"/brand/{brand_id}")

    def brand_create(self, name: str, logo: str, **extra):
        payload = {"name": name, "logo": logo, **extra}
        return self.c.post("/brand/create", json=payload)

    def brand_update(self, brand_id: int, name: str, logo: str, **extra):
        payload = {"name": name, "logo": logo, **extra}
        return self.c.post(f"/brand/update/{brand_id}", json=payload)

    def brand_delete(self, brand_id: int):
        return self.c.get(f"/brand/delete/{brand_id}")
