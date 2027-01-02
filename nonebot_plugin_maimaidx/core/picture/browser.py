import asyncio
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from playwright.async_api import Browser, Page, async_playwright


class ChromiumRenderer:
    """每个 Bot 进程复用一个 Chromium，每次渲染使用独立的浏览器上下文。"""

    def __init__(self, concurrency: int = 4) -> None:
        self._slots = asyncio.Semaphore(concurrency)
        self._lock = asyncio.Lock()
        self._resources = AsyncExitStack()
        self._browser: Browser | None = None
        self._closed = False

    async def _ensure_browser(self) -> Browser:
        """调用方持有生命周期锁，避免并发启动或重建浏览器。"""
        if self._browser is not None and self._browser.is_connected():
            return self._browser

        await self._resources.aclose()
        # 启动失败或被取消时也要停止 Playwright 驱动。
        async with AsyncExitStack() as stack:
            playwright = await stack.enter_async_context(async_playwright())
            browser = await stack.enter_async_context(
                await playwright.chromium.launch(headless=True)
            )
            self._resources = stack.pop_all()
            self._browser = browser
            return browser

    async def start(self) -> None:
        async with self._lock:
            self._closed = False
            await self._ensure_browser()

    async def close(self) -> None:
        async with self._lock:
            self._closed = True
            self._browser = None
            await self._resources.aclose()

    @asynccontextmanager
    async def page(self) -> AsyncGenerator[Page]:
        async with self._slots:
            async with self._lock:
                if self._closed:
                    raise RuntimeError("Chromium 渲染器已关闭")
                browser = await self._ensure_browser()

            async with await browser.new_context() as context:
                yield await context.new_page()


renderer = ChromiumRenderer()
