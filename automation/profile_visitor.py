import time
import random
from database import log_action, log_profile_visit, is_profile_visited, get_today_action_count
from config_loader import get_delays, get_keywords
try:
    from activity_logger import log_action as _log_remote
except ImportError:
    _log_remote = lambda *a, **kw: None
try:
    from safety_check import get_allowed_count
except ImportError:
    get_allowed_count = lambda campaign_id, action_key, campaign_limit: campaign_limit


def auto_visit_profiles(page, max_visits=None, campaign_id=None):
    """
    Search for people by keywords and visit their profiles.
    Profile visits increase visibility and often lead to reciprocal visits.
    """
    delays = get_delays()
    keywords = get_keywords()
    campaign_limit = max_visits or 10

    # Safety layer: enforce campaign progress + global daily limit
    max_visits = get_allowed_count(campaign_id, "profile_visit", campaign_limit)

    if max_visits <= 0:
        print(f"Profile visit cap reached (campaign limit or daily limit). Skipping.")
        return

    total_visited = 0

    print(f"\n=== Auto Profile Visit Session (target: {max_visits} visits) ===")

    for keyword in keywords:
        if total_visited >= max_visits:
            break

        print(f"\n  Searching profiles for: '{keyword}'")
        search_url = f"https://www.linkedin.com/search/results/people/?keywords={keyword.replace(' ', '%20')}&origin=GLOBAL_SEARCH_HEADER"
        page.goto(search_url)

        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except:
            pass
        time.sleep(4)

        # Collect profile links
        profile_links = page.evaluate('''() => {
            let links = [];
            document.querySelectorAll('a[href*="/in/"]').forEach(a => {
                let href = a.href.split("?")[0];
                if (href.includes("/in/") && !links.includes(href)) {
                    links.push(href);
                }
            });
            return links.slice(0, 10);
        }''')

        print(f"  Found {len(profile_links)} profiles")

        for profile_url in profile_links:
            if total_visited >= max_visits:
                break

            if is_profile_visited(profile_url):
                print(f"  Skipping (already visited): {profile_url}")
                continue

            try:
                print(f"  Visiting: {profile_url}")
                page.goto(profile_url)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except:
                    pass

                # Simulate human behavior: scroll through the profile
                time.sleep(3)
                page.evaluate("window.scrollBy(0, 400)")
                time.sleep(2)
                page.evaluate("window.scrollBy(0, 400)")
                time.sleep(2)

                log_profile_visit(profile_url)
                log_action("profile_visit", profile_url)
                _log_remote(campaign_id, "profile_visited", profile_url, "success")
                total_visited += 1
                print(f"  [{total_visited}/{max_visits}] Visited: {profile_url}")

                delay = random.randint(delays["min_seconds"], delays["max_seconds"])
                print(f"  Sleeping {delay}s (anti-detection)...")
                time.sleep(delay)

            except Exception as e:
                print(f"  Error visiting {profile_url}: {e}")
                _log_remote(campaign_id, "action_failed", profile_url, "failed")
                continue

    print(f"\nProfile visit session complete. Visited {total_visited} profiles.")
