"""Human behavior simulation for browser automation.

REQUIREMENT 3: Human behavior engine to reduce LinkedIn bot detection.
Provides functions for realistic user interaction patterns.
"""

import asyncio
import logging
import random

logger = logging.getLogger(__name__)


async def human_delay(min_ms: int = 1000, max_ms: int = 3000) -> None:
    """
    Simulate human reaction time with random delay.
    
    Args:
        min_ms: Minimum delay in milliseconds (default 1000)
        max_ms: Maximum delay in milliseconds (default 3000)
    """
    delay_seconds = random.uniform(min_ms / 1000, max_ms / 1000)
    await asyncio.sleep(delay_seconds)


async def human_scroll(page, scrolls: int = None) -> None:
    """
    Simulate human scrolling behavior on a page.
    
    Args:
        page: Playwright page object
        scrolls: Number of scrolls (random 2-5 if not specified)
    """
    num_scrolls = scrolls or random.randint(2, 5)
    
    for _ in range(num_scrolls):
        scroll_distance = random.randint(200, 800)
        await page.evaluate(
            "window.scrollBy(0, arguments[0])",
            scroll_distance
        )
        logger.debug(f"Scrolled {scroll_distance}px")
        await human_delay(500, 1500)


async def human_mouse_move(page) -> None:
    """
    Simulate human mouse movement on the page.
    
    Args:
        page: Playwright page object
    """
    try:
        box = await page.evaluate(
            "() => ({width: window.innerWidth, height: window.innerHeight})"
        )
        
        x = random.randint(100, max(100, box.get("width", 1280) - 100))
        y = random.randint(100, max(100, box.get("height", 720) - 100))
        
        await page.mouse.move(x, y)
        logger.debug(f"Mouse moved to ({x}, {y})")
    except Exception as exc:
        logger.warning(f"Mouse movement failed: {str(exc)}")


async def human_click_with_delay(page, selector: str) -> None:
    """
    Simulate human click with delay and mouse movement.
    
    Args:
        page: Playwright page object
        selector: CSS selector of element to click
    """
    try:
        await human_delay(300, 800)
        await human_mouse_move(page)
        await human_delay(200, 500)
        await page.click(selector)
        logger.debug(f"Clicked element: {selector}")
        await human_delay(500, 2000)
    except Exception as exc:
        logger.error(f"Click with delay failed for '{selector}': {str(exc)}")
        raise


async def human_type(page, selector: str, text: str) -> None:
    """
    Simulate human typing with realistic keystroke delays.
    
    Args:
        page: Playwright page object
        selector: CSS selector of input element
        text: Text to type
    """
    try:
        await page.click(selector)
        await human_delay(200, 500)
        
        for char in text:
            await page.type(selector, char)
            # Random delay between keystrokes (50-150ms)
            await asyncio.sleep(random.uniform(0.05, 0.15))
        
        logger.debug(f"Typed {len(text)} characters")
    except Exception as exc:
        logger.error(f"Type with delay failed for '{selector}': {str(exc)}")
        raise
