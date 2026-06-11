import time
import random
from smart_locator import hybrid_click
from database import log_action, get_today_action_count
from config_loader import get_delays
try:
    from activity_logger import log_action as _log_remote
except ImportError:
    _log_remote = lambda *a, **kw: None
try:
    from safety_check import get_allowed_count
except ImportError:
    get_allowed_count = lambda campaign_id, action_key, campaign_limit: campaign_limit


def auto_like_feed_posts(page, max_likes=None, campaign_id=None):
    """
    Scroll through the LinkedIn feed and like posts that haven't been liked yet.
    Uses the Hybrid AI Locator for all interactions.
    """
    delays = get_delays()
    campaign_limit = max_likes or 15

    # Safety layer: enforce campaign progress + global daily limit
    remaining = get_allowed_count(campaign_id, "like", campaign_limit)

    if remaining <= 0:
        print(f"Like cap reached (campaign limit or daily limit). Skipping.")
        return

    total_liked = 0

    print(f"\n=== Auto-Like Session (target: {remaining} likes) ===")
    page.goto("https://www.linkedin.com/feed/")
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except:
        pass
    time.sleep(5)

    for scroll_round in range(5):
        if total_liked >= remaining:
            break

        # Find all Like/Reaction buttons that have NOT been pressed yet
        like_buttons = page.evaluate('''() => {
            let buttons = [];
            // LinkedIn uses aria-label="Reaction button state: no reaction" for unliked
            let allBtns = document.querySelectorAll(
                'button[aria-label*="Reaction button state"],' +
                'button[aria-label*="react" i]'
            );
            let idx = 0;
            for (let btn of allBtns) {
                let label = btn.getAttribute('aria-label') || "";
                // Skip already-reacted buttons
                if (label.toLowerCase().includes('no reaction') || !label.toLowerCase().includes('reacted')) {
                    let rect = btn.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) {
                        let id = 'ai-like-' + idx;
                        btn.setAttribute('data-ai-like-id', id);
                        buttons.push({ ai_id: id, label: label });
                        idx++;
                    }
                }
            }
            return buttons;
        }''')

        print(f"  Scroll {scroll_round+1}: Found {len(like_buttons)} unliked posts")

        for btn_info in like_buttons:
            if total_liked >= remaining:
                break

            try:
                loc = page.locator(f'[data-ai-like-id="{btn_info["ai_id"]}"]')
                loc.scroll_into_view_if_needed()
                time.sleep(1)
                loc.click(force=True, timeout=3000)
                total_liked += 1
                log_action("like", btn_info["label"])
                _log_remote(campaign_id, "post_liked", "linkedin_feed", "success")
                print(f"  [{total_liked}/{remaining}] Liked a post")

                # Small random delay between likes
                time.sleep(random.randint(2, 5))
            except Exception as e:
                print(f"  Could not like post: {e}")
                _log_remote(campaign_id, "action_failed", "post_like", "failed")
                continue

        # Scroll down to load more posts
        page.evaluate("window.scrollBy(0, 1000)")
        time.sleep(3)

    print(f"\nLike session complete. Liked {total_liked} posts.")
