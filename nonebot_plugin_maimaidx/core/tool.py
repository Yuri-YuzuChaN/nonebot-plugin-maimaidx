import asyncio
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import aiofiles
from playwright.async_api import Response

from ..resources import pie_html_file
from .picture.browser import renderer

SNAPSHOT_JS = (
    "echarts.getInstanceByDom(document.querySelector('div[_echarts_instance_]'))."
    "getDataURL({type: 'PNG', pixelRatio: 2, excludeComponents: ['toolbox']})"
)


def qqhash(qq: int) -> int:
    days = (
        int(time.strftime("%d", time.localtime(time.time())))
        + 31 * int(time.strftime("%m", time.localtime(time.time())))
        + 77
    )
    return (days * qq) >> 8


async def openfile(file: Path) -> dict | list:
    async with aiofiles.open(file, "r", encoding="utf-8") as f:
        data = json.loads(await f.read())
    return data


async def writefile(file: Path, data: Any) -> bool:
    async with aiofiles.open(file, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=4))
    return True


async def run_chrome_to_base64(html_file: Path = pie_html_file) -> str:
    async with renderer.page() as page:
        await page.goto(html_file.resolve().as_uri())
        await asyncio.sleep(2)

        content: str = await page.evaluate(SNAPSHOT_JS)

    content_array = content.split(",")
    if len(content_array) != 2:
        raise OSError(content_array)

    return "base64://" + content_array[-1]


async def render(
    route: str,
    data: str,
    *,
    base_url: str = "http://127.0.0.1:9178/game/maimai",
) -> bytes:
    async with renderer.page() as page:
        cover_url = urljoin(base_url, "/cover/")
        missing_covers: set[str] = set()
        if route in ("/table/rating/completion", "/table/rating/incomplete"):
            cover_pattern = re.compile(rf"{re.escape(cover_url)}[1-9]\d*\.png")

            def check_cover(response: Response) -> None:
                if response.status == 404 and cover_pattern.fullmatch(response.url):
                    missing_covers.add(response.url)

            page.on("response", check_cover)

        await page.add_init_script(f"window.__RENDER_DATA__ = {data}")
        response = await page.goto(base_url.rstrip("/") + route)
        if response is None or not response.ok:
            raise RuntimeError(f"无法加载模板 {route}")

        card = page.locator(
            "#root > main[data-route-index], "
            ":is(#card, #root > main):is([data-status=ready], [data-status=error])"
        )
        await card.wait_for()
        if missing_covers and await card.get_attribute("data-status") == "error":
            # 与本地绘图一致，仅将缺失的曲绘替换为默认图，保留全部谱面。
            for url in missing_covers.copy():
                await page.route(
                    url, lambda request: request.continue_(url=cover_url + "0.png")
                )
            await page.reload()
            await card.wait_for()
        if await card.get_attribute("data-route-index") is not None:
            raise ValueError(f"找不到模板 {route}")
        if await card.get_attribute("data-status") == "error":
            raise RuntimeError(await card.get_by_role("alert").inner_text())
        return await card.screenshot(type="png")
