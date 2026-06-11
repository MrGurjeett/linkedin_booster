"""
warmup_actions.py
-----------------
Playwright-based warmup actions that simulate natural LinkedIn activity.
Each function is self-contained: navigates to the feed, performs the action,
applies a random human-like delay, and logs to the local SQLite database.

Public API
----------
visit_random_profile(page) -> str | None
like_post(page)            -> str | None
comment_post(page, comment_text=None) -> str | None
random_delay(min_seconds, max_seconds)
"""

import time
import random
from database import log_action

# ---------------------------------------------------------------------------
# Short, natural-sounding warmup comments (no AI required, no API key needed)
# ---------------------------------------------------------------------------
WARMUP_COMMENTS = [
    "Great post!",
    "Interesting perspective!",
    "Thanks for sharing!",
    "Really valuable insight.",
    "This resonates with me.",
    "Well said!",
    "Couldn't agree more.",
    "Very timely topic.",
    "Appreciate you sharing this.",
    "Food for thought!",
    "Spot on!",
    "Love this take.",
    "So true — thanks for posting!",
    "This is exactly what I needed to read today.",
    "Always learning something new here.",
]


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def random_delay(min_seconds: float = 5, max_seconds: float = 15) -> None:
    """Sleep for a random duration to mimic human browsing behaviour."""
    duration = random.uniform(min_seconds, max_seconds)
    time.sleep(duration)


def _scroll_feed(page, rounds: int = 3, pixels: int = 700) -> None:
    """Scroll the feed a few times to load more content."""
    for _ in range(rounds):
        page.evaluate(f"window.scrollBy(0, {pixels})")
        time.sleep(random.uniform(1.0, 2.0))


def _load_feed(page) -> None:
    """Navigate to the LinkedIn feed and wait for it to load."""
    page.goto("https://www.linkedin.com/feed/")
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    time.sleep(random.uniform(2.5, 4.0))


# ---------------------------------------------------------------------------
# visit_random_profile
# ---------------------------------------------------------------------------

def visit_random_profile(page) -> str | None:
    """
    Open the LinkedIn feed, collect visible /in/ profile links,
    randomly pick one, visit it, and pause to simulate reading.

    Returns the URL that was visited, or None if none could be found.
    """
    print("\n[Warmup] Visiting a random profile...")
    try:
        _load_feed(page)
        _scroll_feed(page, rounds=3)

        # Collect unique profile URLs visible on the feed
        profile_links: list[str] = page.evaluate('''() => {
            const seen = new Set();
            const links = [];
            document.querySelectorAll('a[href*="/in/"]').forEach(a => {
                // Strip query params; keep only clean /in/<slug> URLs
                const href = a.href.split("?")[0].split("#")[0];
                if (
                    href.match(/linkedin\\.com\\/in\\/[^/]+\\/?$/) &&
                    !seen.has(href)
                ) {
                    seen.add(href);
                    links.push(href);
                }
            });
            return links.slice(0, 20);
        }''')

        if not profile_links:
            print("  [visit_random_profile] No profile links found in feed.")
            log_action("profile_visited", "no_profiles_found")
            return None

        target_url = random.choice(profile_links)
        print(f"  → {target_url}")

        page.goto(target_url)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass

        # Scroll down the profile to look natural
        _scroll_feed(page, rounds=2, pixels=500)

        # Human-like pause (5–10 s) before moving on
        random_delay(5, 10)

        log_action("profile_visited", target_url)
        print("  ✓ Profile visited.")
        return target_url

    except Exception as exc:
        msg = str(exc)[:80]
        print(f"  [visit_random_profile] Error: {msg}")
        log_action("profile_visited", f"error:{msg}")
        return None


# ---------------------------------------------------------------------------
# like_post
# ---------------------------------------------------------------------------

def like_post(page) -> str | None:
    """
    Open the LinkedIn feed, locate an unliked post, and click Like.

    Returns the aria-label of the button that was clicked, or None.
    """
    print("\n[Warmup] Liking a post...")
    try:
        _load_feed(page)
        _scroll_feed(page, rounds=2)

        # Tag all visible, un-reacted Like buttons with a unique data attribute
        # so we can target them with a stable locator.
        like_buttons: list[dict] = page.evaluate('''() => {
            const results = [];
            const selectors = [
                'button[aria-label*="React Like"][aria-pressed="false"]',
                'button[aria-label*="Reaction button state: no reaction"]',
                'button[aria-label*="Like"][aria-pressed="false"]',
            ];
            let idx = 0;
            for (const sel of selectors) {
                document.querySelectorAll(sel).forEach(btn => {
                    const rect = btn.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) {
                        const id = "wm-like-" + idx;
                        btn.setAttribute("data-wm-like-id", id);
                        results.push({ id, label: btn.getAttribute("aria-label") || "" });
                        idx++;
                    }
                });
                if (results.length > 0) break;   // stop on first selector that works
            }
            return results;
        }''')

        if not like_buttons:
            print("  [like_post] No likeable posts found.")
            log_action("post_liked", "no_posts_found")
            return None

        chosen = random.choice(like_buttons)
        locator = page.locator(f'[data-wm-like-id="{chosen["id"]}"]')
        locator.scroll_into_view_if_needed()
        time.sleep(random.uniform(0.8, 1.5))
        locator.click(force=True, timeout=6000)

        random_delay(3, 8)

        label = chosen["label"][:80]
        log_action("post_liked", label)
        print(f"  ✓ Post liked ({label[:40]}…)")
        return label

    except Exception as exc:
        msg = str(exc)[:80]
        print(f"  [like_post] Error: {msg}")
        log_action("post_liked", f"error:{msg}")
        return None


# ---------------------------------------------------------------------------
# comment_post
# ---------------------------------------------------------------------------

def comment_post(page, comment_text: str | None = None) -> str | None:
    """
    Open the LinkedIn feed, click a random Comment button, type a short
    message, and submit it with Ctrl+Enter.

    Returns the comment text that was posted, or None on failure.
    """
    print("\n[Warmup] Commenting on a post...")

    if comment_text is None:
        comment_text = random.choice(WARMUP_COMMENTS)

    try:
        _load_feed(page)
        _scroll_feed(page, rounds=3)

        # Collect all comment-trigger buttons
        comment_buttons = page.query_selector_all(
            'button[aria-label*="omment" i]'   # matches "Comment", "comments"
        )

        if not comment_buttons:
            print("  [comment_post] No comment buttons found.")
            log_action("post_commented", "no_posts_found")
            return None

        btn = random.choice(comment_buttons)
        btn.scroll_into_view_if_needed()
        time.sleep(random.uniform(0.8, 1.5))
        btn.click()
        time.sleep(random.uniform(1.5, 2.5))   # wait for comment box to appear

        # LinkedIn uses a contenteditable div for comment input
        comment_box = page.query_selector(
            'div.ql-editor[contenteditable="true"], '
            'div[role="textbox"][contenteditable="true"]'
        )

        if not comment_box:
            print("  [comment_post] Comment input not found after clicking.")
            log_action("post_commented", "input_not_found")
            return None

        comment_box.click()
        time.sleep(0.4)
        # Type with a small per-character delay to mimic human typing
        comment_box.type(comment_text, delay=random.randint(60, 120))
        time.sleep(random.uniform(0.8, 1.5))

        # Submit: Ctrl+Enter is the standard LinkedIn shortcut
        comment_box.press("Control+Enter")
        time.sleep(random.uniform(2.0, 3.0))

        random_delay(5, 10)

        log_action("post_commented", comment_text[:80])
        print(f'  ✓ Comment posted: "{comment_text}"')
        return comment_text

    except Exception as exc:
        msg = str(exc)[:80]
        print(f"  [comment_post] Error: {msg}")
        log_action("post_commented", f"error:{msg}")
        return None
