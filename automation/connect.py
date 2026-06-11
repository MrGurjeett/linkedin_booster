import random
import time
from smart_locator import hybrid_click
from database import log_action, log_connection_sent, is_connection_sent, get_today_action_count
from config_loader import get_delays, get_keywords
try:
    from activity_logger import log_action as _log_remote
except ImportError:
    _log_remote = lambda *a, **kw: None
try:
    from safety_check import get_allowed_count
except ImportError:
    get_allowed_count = lambda campaign_id, action_key, campaign_limit: campaign_limit


def search_and_connect(page, max_connections=None, campaign_id=None):
    """
    Search LinkedIn for people matching config keywords and send connection requests.
    Uses the Hybrid AI Locator for all interactions.
    """
    delays = get_delays()
    keywords = get_keywords()

    # Default campaign limit if none provided
    campaign_limit = max_connections or 10

    # Safety layer: enforce campaign progress + global daily limit
    remaining = get_allowed_count(campaign_id, "connection_sent", campaign_limit)

    if remaining <= 0:
        print(f"Connection cap reached (campaign limit or daily limit). Skipping.")
        return

    total_sent = 0

    for keyword in keywords:
        if total_sent >= remaining:
            break

        print(f"\n=== Searching for: '{keyword}' ===")
        search_url = f"https://www.linkedin.com/search/results/people/?keywords={keyword.replace(' ', '%20')}&origin=GLOBAL_SEARCH_HEADER"
        page.goto(search_url)

        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except:
            pass
        time.sleep(4)

        # Collect profile links from search results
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

        print(f"  Found {len(profile_links)} profiles for '{keyword}'")

        for profile_url in profile_links:
            if total_sent >= remaining:
                break

            if is_connection_sent(profile_url):
                print(f"  Skipping (already sent): {profile_url}")
                continue

            success = send_single_connection(page, profile_url)
            if success:
                total_sent += 1
                log_connection_sent(profile_url)
                log_action("connection_sent", profile_url)
                _log_remote(campaign_id, "connection_sent", profile_url, "success")
                print(f"  [{total_sent}/{remaining}] Connection sent: {profile_url}")
            else:
                _log_remote(campaign_id, "action_failed", profile_url, "failed")

            delay = random.randint(delays["min_seconds"], delays["max_seconds"])
            print(f"  Sleeping {delay}s (anti-detection)...")
            time.sleep(delay)

    print(f"\nConnection session complete. Sent {total_sent} new connection requests today.")


def send_single_connection(page, profile_url):
    """Visit a profile and send a connection request using the Hybrid Locator."""
    try:
        print(f"\n  Opening profile: {profile_url}")
        page.goto(profile_url)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except:
            pass
        time.sleep(3)

        # Try to click the Connect button
        clicked = hybrid_click(
            page,
            intent="Connect button to send a LinkedIn connection request to this person",
            primary_selectors=[
                'button:has-text("Connect"):visible',
                'button[aria-label*="connect" i]:visible',
            ],
            heuristic_keywords=["Connect"]
        )

        if not clicked:
            # Sometimes Connect is hidden under "More" menu
            print("  Connect not directly visible, trying More menu...")
            hybrid_click(
                page,
                intent="More actions button or dropdown menu on LinkedIn profile",
                primary_selectors=[
                    'button:has-text("More"):visible',
                    'button[aria-label="More actions"]:visible',
                ],
                heuristic_keywords=["More"]
            )
            time.sleep(2)

            clicked = hybrid_click(
                page,
                intent="Connect option in the dropdown menu to send connection request",
                heuristic_keywords=["Connect"]
            )

        if not clicked:
            print("  Could not find Connect button on this profile.")
            return False

        time.sleep(2)

        # Handle the "Send without a note" / "Send" dialog
        sent = hybrid_click(
            page,
            intent="Send now button to confirm and send the connection request without a note",
            primary_selectors=[
                'button:has-text("Send without a note"):visible',
                'button:has-text("Send"):visible',
                'button[aria-label="Send now"]:visible',
            ],
            heuristic_keywords=["Send without a note", "Send now", "Send"]
        )

        if sent:
            print(f"  Connection request sent to {profile_url}")
            return True
        else:
            print(f"  Could not confirm connection request for {profile_url}")
            return False

    except Exception as e:
        print(f"  Error connecting to {profile_url}: {e}")
        return False


def send_connections(page, profile_urls, min_delay=60, max_delay=180):
    """Legacy function: send connections to a list of specific profile URLs."""
    for profile in profile_urls:
        if is_connection_sent(profile):
            print(f"Skipping (already sent): {profile}")
            continue

        success = send_single_connection(page, profile)
        if success:
            log_connection_sent(profile)
            log_action("connection_sent", profile)

        delay = random.randint(min_delay, max_delay)
        print(f"Sleeping {delay}s...")
        time.sleep(delay)