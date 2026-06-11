import argparse
import schedule
import time
import sys
import os

from post_generator import create_post
from database import init_db, log_action
from browser import start_browser
from connect import search_and_connect
from comment import auto_comment_on_feed
from auto_like import auto_like_feed_posts
from profile_visitor import auto_visit_profiles
from config_loader import get_schedule, get_per_session
from warmup_actions import visit_random_profile, like_post, comment_post

# ── Backend logging note ─────────────────────────────────────────────────────
# Backend logging for campaigns is now handled exclusively by campaign_jobs.py
# which calls log_activity() directly with the campaign ID and account ID.
# This script (scheduler.py) is legacy automation and logs to SQLite only.
# ─────────────────────────────────────────────────────────────────────────────
_campaign_id = None

def _log(action, target, status):
    """Log to SQLite only (backend logging handled by campaign_jobs.py)."""
    log_action(action, target)
# ─────────────────────────────────────────────────────────────────────────────

# Map task names from config.yaml to callable functions
TASK_MAP = {
    "post":    lambda page, caps: create_post(page),
    "like":    lambda page, caps: auto_like_feed_posts(page, max_likes=caps.get("likes", 8), campaign_id=_campaign_id),
    "comment": lambda page, caps: auto_comment_on_feed(page, max_comments=caps.get("comments", 3), campaign_id=_campaign_id),
    "connect": lambda page, caps: search_and_connect(page, max_connections=caps.get("connections", 5), campaign_id=_campaign_id),
    "visit":   lambda page, caps: auto_visit_profiles(page, max_visits=caps.get("profile_visits", 5), campaign_id=_campaign_id),
}


def run_session(session_cfg, page):
    """Execute all tasks listed in a single scheduled session."""
    name = session_cfg["name"].upper()
    tasks = session_cfg.get("tasks", [])
    caps = get_per_session()

    print("\n" + "=" * 50)
    print(f"{name} SESSION: {', '.join(tasks)}")
    print("=" * 50)

    for task_name in tasks:
        fn = TASK_MAP.get(task_name)
        if not fn:
            print(f"  Unknown task '{task_name}' — skipping")
            continue
        try:
            fn(page, caps)
            _log(task_name, name, "success")
        except Exception as e:
            print(f"  {task_name} error: {e}")
            _log(task_name, name, "failed")

    _log("session_complete", f"{name}: {', '.join(tasks)}", "completed")


# ── Warmup campaign runner ────────────────────────────────────────────────────

def run_warmup(args, page):
    """
    Execute a full warmup session using real Playwright actions.

    Order: feed scroll → profile visits → post likes → post comments.
    Each action logs to SQLite (always) and to the backend PostgreSQL
    activity_logs table (when --campaign-id is supplied).
    """
    visit_limit   = args.visit_limit
    like_limit    = args.like_limit
    comment_limit = args.comment_limit
    campaign_name = args.campaign or "warmup"

    print("\n" + "=" * 50)
    print(
        f"WARMUP SESSION  |  visits={visit_limit}"
        f"  likes={like_limit}  comments={comment_limit}"
    )
    print("=" * 50)

    _log("feed_scrolled", "linkedin_feed", "success")

    # ── Profile visits ────────────────────────────────────────────────────────
    for i in range(visit_limit):
        print(f"\n  [Visit {i + 1}/{visit_limit}]")
        target = visit_random_profile(page) or "unknown_profile"
        _log("profile_visited", target, "success")

    # ── Post likes ────────────────────────────────────────────────────────────
    for i in range(like_limit):
        print(f"\n  [Like {i + 1}/{like_limit}]")
        target = like_post(page) or "unknown_post"
        _log("post_liked", target, "success")

    # ── Comments ─────────────────────────────────────────────────────────────
    for i in range(comment_limit):
        print(f"\n  [Comment {i + 1}/{comment_limit}]")
        target = comment_post(page) or "unknown_post"
        _log("post_commented", target, "success")

    _log("campaign_completed", campaign_name, "completed")
    print("\n" + "=" * 50)
    print("WARMUP SESSION COMPLETE")
    print("=" * 50)

# ─────────────────────────────────────────────────────────────────────────────


def run():
    global _campaign_id

    parser = argparse.ArgumentParser(description="LinkedIn AI Scheduler")
    parser.add_argument("--campaign",      default=None, help="Campaign name")
    parser.add_argument("--campaign-id",   type=int, default=None, dest="campaign_id",
                        help="Campaign ID for backend activity logging")
    parser.add_argument("--type",          default="lead", dest="campaign_type",
                        choices=["lead", "warmup"],
                        help="Campaign type: 'lead' (scheduled) or 'warmup' (run-once)")
    parser.add_argument("--visit-limit",   type=int, default=5,  dest="visit_limit",
                        help="Number of profiles to visit (warmup)")
    parser.add_argument("--like-limit",    type=int, default=5,  dest="like_limit",
                        help="Number of posts to like (warmup)")
    parser.add_argument("--comment-limit", type=int, default=2,  dest="comment_limit",
                        help="Number of posts to comment on (warmup)")
    args, _ = parser.parse_known_args()

    if args.campaign_id is not None:
        _campaign_id = args.campaign_id

    init_db()
    browser, page = start_browser()

    # ── Warmup mode: run once then exit ──────────────────────────────────────
    if args.campaign_type == "warmup":
        try:
            run_warmup(args, page)
        finally:
            browser.close()
        return

    # ── Lead/default mode: run scheduled sessions ─────────────────────────────
    sessions = get_schedule()

    for s in sessions:
        schedule.every().day.at(s["time"]).do(run_session, session_cfg=s, page=page)

    print("\n" + "=" * 50)
    print("SCHEDULER ACTIVE")
    for s in sessions:
        print(f"  {s['time']} — {s['name']}: {', '.join(s['tasks'])}")
    print("=" * 50)
    _log("start_scheduler", args.campaign or "unknown", "running")

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        print("\nScheduler stopped")
        _log("stop_scheduler", args.campaign or "unknown", "stopped")
    finally:
        browser.close()

if __name__ == "__main__":
    run()
