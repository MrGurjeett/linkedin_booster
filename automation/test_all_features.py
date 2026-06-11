"""
End-to-end test runner for all engagement features.
Runs each feature with reduced limits for safe testing.
"""
import argparse
import sys
import time
from database import init_db
init_db()

# --- Parse CLI arguments ---
_parser = argparse.ArgumentParser(description="LinkedIn all-features runner")
_parser.add_argument("--campaign-id",   type=int, default=None, dest="campaign_id")
_parser.add_argument("--campaign",      default=None)
_parser.add_argument("--visit-limit",   type=int, default=1,    dest="visit_limit")
_parser.add_argument("--like-limit",    type=int, default=3,    dest="like_limit")
_parser.add_argument("--comment-limit", type=int, default=1,    dest="comment_limit")
_args, _ = _parser.parse_known_args()
campaign_id = _args.campaign_id

# --- Step 1: Browser launch & login ---
print("=" * 50)
print("STEP 1: Browser launch & LinkedIn login")
print("=" * 50)
from browser import start_browser
browser, page = start_browser()
print("Browser started, waiting for feed to settle...")
time.sleep(5)

# --- Step 2: Auto-Like ---
print("\n" + "=" * 50)
print("STEP 2: Auto-Like (limit to 3 for testing)")
print("=" * 50)
try:
    from auto_like import auto_like_feed_posts
    auto_like_feed_posts(page, max_likes=_args.like_limit, campaign_id=campaign_id)
except Exception as e:
    print(f"Auto-Like ERROR: {e}")

# --- Step 3: Auto-Comment ---
print("\n" + "=" * 50)
print("STEP 3: Auto-Comment (limit to 1 for testing)")
print("=" * 50)
try:
    from comment import auto_comment_on_feed
    auto_comment_on_feed(page, max_comments=_args.comment_limit, campaign_id=campaign_id)
except Exception as e:
    print(f"Auto-Comment ERROR: {e}")

# --- Step 4: Profile Visits ---
print("\n" + "=" * 50)
print("STEP 4: Profile Visit (limit to 1 for testing)")
print("=" * 50)
try:
    from profile_visitor import auto_visit_profiles
    auto_visit_profiles(page, max_visits=_args.visit_limit, campaign_id=campaign_id)
except Exception as e:
    print(f"Profile Visit ERROR: {e}")

# --- Step 5: Auto-Connect ---
print("\n" + "=" * 50)
print("STEP 5: Auto-Connect (limit to 1 for testing)")
print("=" * 50)
try:
    from connect import search_and_connect
    search_and_connect(page, max_connections=1, campaign_id=campaign_id)
except Exception as e:
    print(f"Auto-Connect ERROR: {e}")

print("\n" + "=" * 50)
print("ALL TESTS COMPLETE")
print("=" * 50)

# Allow interactive inspection when run directly from a terminal
import sys
if sys.stdin.isatty():
    input("Press ENTER to close browser...")
browser.close()
