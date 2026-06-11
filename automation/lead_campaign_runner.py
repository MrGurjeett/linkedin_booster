"""
lead_campaign_runner.py
-----------------------
Deterministic outreach pipeline for "lead" campaigns.

Workflow per lead (status == "pending"):
  1. Fetch leads from DB
  2. Open LinkedIn profile
  3. Like 1-2 recent posts (warm-up engagement)
  4. Comment on 1-2 recent posts (engagement signal)
  5. Send connection request (with message as note if provided)
  6. Send DM message (mandatory — uses default template if none given)
  7. Update lead status + last_action in DB
  8. Log every action via activity_logger

Usage (called by tasks.py):
    python lead_campaign_runner.py \
        --campaign-id 12 \
        --message-template "Hi {{name}}, would love to connect!"
"""

import argparse
import os
import random
import sys
import time

# ── path setup ────────────────────────────────────────────────────────────────
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _here)

_backend = os.path.abspath(os.path.join(_here, "..", "linkedin-backend"))
if _backend not in sys.path:
    sys.path.insert(0, _backend)
# ─────────────────────────────────────────────────────────────────────────────

from database import init_db
from browser import start_browser
from smart_locator import hybrid_click

# ── Constants ─────────────────────────────────────────────────────────────────

# Default DM/note used when no --message-template is provided
DEFAULT_MESSAGE = "Hi {name}, I would love to connect."

# Rotating pool of short generic post comments (used when no AI key is present)
_COMMENT_POOL = [
    "Great insights — thanks for sharing this!",
    "Really valuable perspective. Appreciate the post!",
    "Well said. This resonates with a lot of what I've been seeing lately.",
    "Excellent point. This kind of thinking drives real change.",
    "Thoughtful post. Thanks for putting this out there!",
    "Totally agree — more people should read this.",
    "Very insightful. Looking forward to more content like this.",
    "This is spot on. Thanks for sharing your experience!",
]
# ─────────────────────────────────────────────────────────────────────────────


def fetch_leads(campaign_id: int) -> list:
    """
    Return all actionable leads for this campaign.

    Excluded statuses (fully processed or permanently failed):
    - "completed"  → all outreach steps finished
    - "failed"     → permanently failed, do not retry

    All other statuses (pending, connection_sent, contacted, replied, etc.)
    are included so partially-processed leads are always retried.

    Only leads with a non-empty linkedin_url are returned.
    """
    from app.database import SessionLocal
    from app.models import Lead
    db = SessionLocal()
    try:
        print(f"  [runner] Fetching leads for campaign: {campaign_id}")

        # Count all leads for this campaign regardless of status or url
        total_in_db = db.query(Lead).filter(Lead.campaign_id == campaign_id).count()
        print(f"  [runner] Total leads in DB for campaign {campaign_id}: {total_in_db}")

        leads = (
            db.query(Lead)
            .filter(
                Lead.campaign_id == campaign_id,
                Lead.status.notin_(["completed", "failed"]),
                Lead.linkedin_url.isnot(None),
                Lead.linkedin_url != "",
            )
            .all()
        )

        print(f"  [runner] Total leads found: {len(leads)}")

        result = [
            {
                "id":           l.id,
                "name":         l.name or f"lead_{l.id}",
                "company":      l.company or "",
                "linkedin_url": l.linkedin_url,
                "status":       l.status,
            }
            for l in leads
        ]
        print(f"  [runner] fetch_leads: campaign_id={campaign_id} → "
              f"{total_in_db} row(s) in DB, {len(result)} with linkedin_url")
        return result
    finally:
        db.close()


def update_lead(lead_id: int, status: str, last_action: str) -> None:
    """Update lead status and last_action directly in the DB."""
    from app.database import SessionLocal
    from app.models import Lead
    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if lead:
            lead.status = status
            lead.last_action = last_action
            db.commit()
    except Exception as exc:
        print(f"  [runner] update_lead failed: {exc}")
    finally:
        db.close()


# ── LinkedIn automation helpers ───────────────────────────────────────────────

def visit_profile(page, url: str) -> None:
    """Navigate to a profile and simulate reading it."""
    page.goto(url)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    time.sleep(random.uniform(3.0, 5.0))
    page.evaluate("window.scrollBy(0, 400)")
    time.sleep(random.uniform(1.5, 2.5))
    page.evaluate("window.scrollBy(0, 400)")
    time.sleep(random.uniform(1.0, 2.0))


def like_recent_posts(page, profile_url: str, max_likes: int = 2) -> int:
    """
    Navigate to the lead's recent activity and like up to max_likes posts.
    Returns the number of posts successfully liked.
    """
    liked = 0
    try:
        activity_url = profile_url.rstrip("/") + "/recent-activity/all/"
        page.goto(activity_url)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        time.sleep(random.uniform(2.5, 4.0))

        # Scroll to load posts
        page.evaluate("window.scrollBy(0, 600)")
        time.sleep(random.uniform(1.5, 2.5))

        # Find like buttons that haven't been pressed yet
        selectors = [
            'button[aria-label*="React Like"]:not([aria-pressed="true"])',
            'button.react-button__trigger:not([aria-pressed="true"])',
            'button[aria-label^="Like"]:not([aria-pressed="true"])',
        ]

        for sel in selectors:
            if liked >= max_likes:
                break
            try:
                buttons = page.locator(sel).all()
                for btn in buttons[: max_likes - liked]:
                    try:
                        if btn.is_visible(timeout=2000):
                            btn.scroll_into_view_if_needed()
                            btn.click()
                            liked += 1
                            print(f"  [runner] ✓ post liked ({liked}/{max_likes})")
                            time.sleep(random.uniform(2.0, 4.0))
                    except Exception:
                        continue
            except Exception:
                continue

    except Exception as exc:
        print(f"  [runner] like_recent_posts error: {exc}")

    return liked


def comment_on_lead_posts(page, profile_url: str, max_comments: int = 2) -> int:
    """
    Navigate to the lead's recent activity and leave a comment on up to
    max_comments posts. Uses a rotating pool of professional generic comments.
    Returns the number of posts successfully commented on.
    """
    commented = 0
    try:
        activity_url = profile_url.rstrip("/") + "/recent-activity/all/"
        page.goto(activity_url)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        time.sleep(random.uniform(2.5, 4.0))

        # Scroll to load posts
        for _ in range(2):
            page.evaluate("window.scrollBy(0, 600)")
            time.sleep(random.uniform(1.0, 2.0))

        # Selectors for comment buttons on posts in the activity feed
        comment_btn_selectors = [
            'button[aria-label^="Comment"]:visible',
            'button[aria-label*="comment" i]:visible',
            'button.comment-button:visible',
            'button:has-text("Comment"):visible',
        ]

        comment_buttons = []
        for sel in comment_btn_selectors:
            try:
                btns = page.locator(sel).all()
                if btns:
                    comment_buttons = btns
                    break
            except Exception:
                continue

        if not comment_buttons:
            print(f"  [runner] No comment buttons found on activity page")
            return 0

        for btn in comment_buttons[:max_comments]:
            try:
                if not btn.is_visible(timeout=2000):
                    continue
                btn.scroll_into_view_if_needed()
                btn.click()
                time.sleep(random.uniform(1.5, 2.5))

                # Find the comment text box (contenteditable)
                comment_box = None
                for sel in [
                    'div.ql-editor[contenteditable="true"]',
                    'div[role="textbox"][aria-label*="comment" i]',
                    'div[contenteditable="true"].ql-editor',
                    'div[contenteditable="true"]',
                ]:
                    try:
                        loc = page.locator(sel).last
                        if loc.is_visible(timeout=3000):
                            comment_box = loc
                            break
                    except Exception:
                        pass

                if not comment_box:
                    print(f"  [runner] Comment text box not found — skipping post")
                    continue

                # Pick a comment from the rotating pool
                comment_text = _COMMENT_POOL[commented % len(_COMMENT_POOL)]
                comment_box.click()
                time.sleep(0.5)
                page.keyboard.insert_text(comment_text)
                time.sleep(random.uniform(1.0, 1.5))

                # Submit the comment
                submitted = hybrid_click(
                    page,
                    intent="Submit or post comment button",
                    primary_selectors=[
                        'button.comments-comment-box__submit-button:enabled',
                        'button[aria-label="Post comment"]:enabled',
                        'button:has-text("Post"):enabled',
                    ],
                    heuristic_keywords=["Post", "Submit"],
                )

                if submitted:
                    commented += 1
                    print(f"  [runner] ✓ post commented ({commented}/{max_comments}): {comment_text[:50]}")
                    time.sleep(random.uniform(3.0, 6.0))
                else:
                    # Press Ctrl+Enter as fallback
                    try:
                        comment_box.press("Control+Enter")
                        time.sleep(random.uniform(2.0, 3.0))
                        commented += 1
                        print(f"  [runner] ✓ post commented via Ctrl+Enter ({commented}/{max_comments})")
                    except Exception:
                        print(f"  [runner] Comment submit failed — skipping post")

            except Exception as exc:
                print(f"  [runner] comment error on one post: {exc}")
                continue

    except Exception as exc:
        print(f"  [runner] comment_on_lead_posts error: {exc}")

    return commented


def send_connection(page, profile_url: str, note: str | None = None) -> bool:
    """
    Visit profile and send a connection request.
    If `note` is provided, try to add it (LinkedIn allows up to 300 chars).
    Returns True on success.
    """
    try:
        page.goto(profile_url)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        time.sleep(random.uniform(2.5, 3.5))

        # Try direct Connect button
        clicked = hybrid_click(
            page,
            intent="Connect button to send a LinkedIn connection request",
            primary_selectors=[
                'button:has-text("Connect"):visible',
                'button[aria-label*="connect" i]:visible',
            ],
            heuristic_keywords=["Connect"],
        )

        if not clicked:
            # Fallback: Connect is under "More" menu
            hybrid_click(
                page,
                intent="More actions dropdown on LinkedIn profile",
                primary_selectors=[
                    'button:has-text("More"):visible',
                    'button[aria-label="More actions"]:visible',
                ],
                heuristic_keywords=["More"],
            )
            time.sleep(random.uniform(1.0, 2.0))
            clicked = hybrid_click(
                page,
                intent="Connect option in the More dropdown",
                heuristic_keywords=["Connect"],
            )

        if not clicked:
            print(f"  [runner] Connect button not found: {profile_url}")
            return False

        time.sleep(random.uniform(1.5, 2.5))

        # Optionally add a note
        if note:
            added = hybrid_click(
                page,
                intent="Add a note button to attach a personal message to the connection request",
                primary_selectors=[
                    'button:has-text("Add a note"):visible',
                    'button[aria-label*="note" i]:visible',
                ],
                heuristic_keywords=["Add a note"],
            )
            if added:
                time.sleep(random.uniform(0.8, 1.5))
                note_box = page.query_selector('textarea[name="message"]')
                if note_box:
                    note_box.fill(note[:300])
                    time.sleep(random.uniform(0.5, 1.0))

        sent = hybrid_click(
            page,
            intent="Send now button to confirm and submit the connection request",
            primary_selectors=[
                'button:has-text("Send without a note"):visible',
                'button:has-text("Send now"):visible',
                'button:has-text("Send"):visible',
                'button[aria-label="Send now"]:visible',
            ],
            heuristic_keywords=["Send without a note", "Send now", "Send"],
        )
        if sent:
            time.sleep(random.uniform(1.5, 2.5))
            print(f"  [runner] ✓ Connection sent: {profile_url}")
            return True
        print(f"  [runner] Send button not found: {profile_url}")
        return False

    except Exception as exc:
        print(f"  [runner] Connection error on {profile_url}: {exc}")
        return False


def send_message(page, profile_url: str, message_text: str) -> bool:
    """
    Open the message dialog on a LinkedIn profile and send a message.
    Returns True on success.
    """
    try:
        page.goto(profile_url)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        time.sleep(random.uniform(2.5, 3.5))

        # Click "Message" button
        clicked = hybrid_click(
            page,
            intent="Message button to open a direct message conversation with this person",
            primary_selectors=[
                'button:has-text("Message"):visible',
                'a:has-text("Message"):visible',
                'button[aria-label*="message" i]:visible',
            ],
            heuristic_keywords=["Message"],
        )

        if not clicked:
            print(f"  [runner] Message button not found: {profile_url}")
            return False

        time.sleep(random.uniform(1.5, 2.5))

        # Dismiss any typeahead / autocomplete dropdown that may intercept clicks
        try:
            page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass

        # Type in the message box
        msg_box = None
        for sel in [
            'div.msg-form__contenteditable[contenteditable="true"]',
            'div[role="textbox"][aria-label*="message" i]',
            'div[aria-label="Write a message…"][contenteditable="true"]',
            'div[contenteditable="true"].msg-form__message-texteditor',
            'div[contenteditable="true"]',
        ]:
            try:
                loc = page.locator(sel).last
                if loc.is_visible(timeout=3000):
                    msg_box = loc
                    break
            except Exception:
                pass

        if not msg_box:
            print(f"  [runner] Message text box not found: {profile_url}")
            return False

        # Use force=True in case a dropdown overlay is still partially covering
        try:
            msg_box.click(force=True)
        except Exception:
            msg_box.click()
        time.sleep(0.5)

        # Dismiss typeahead again after clicking (may reappear)
        try:
            typeahead = page.locator('div.msg-connections-typeahead-container')
            if typeahead.is_visible(timeout=1500):
                page.keyboard.press("Escape")
                time.sleep(0.5)
        except Exception:
            pass
        page.keyboard.insert_text(message_text)
        time.sleep(random.uniform(1.0, 1.5))

        # Submit
        sent = hybrid_click(
            page,
            intent="Send message button to submit and deliver the typed message",
            primary_selectors=[
                'button.msg-form__send-button:enabled',
                'button[aria-label="Send"]:enabled',
                'button:has-text("Send"):enabled',
            ],
            heuristic_keywords=["Send"],
        )

        if sent:
            time.sleep(random.uniform(1.5, 2.5))
            print(f"  [runner] ✓ Message sent: {profile_url}")
            return True
        print(f"  [runner] Message send button not found: {profile_url}")
        return False

    except Exception as exc:
        print(f"  [runner] Message error on {profile_url}: {exc}")
        return False


# ── Main outreach pipeline ────────────────────────────────────────────────────

def run(campaign_id: int, message_template: str,
        connection_limit=None, message_limit=None,
        like_limit=None, comment_limit=None) -> None:
    """Full lead outreach pipeline."""
    init_db()

    print("\n" + "=" * 55)
    print(f"LEAD CAMPAIGN RUNNER  |  campaign_id={campaign_id}")
    print(f"  limits: connections={connection_limit}  messages={message_limit}  likes={like_limit}  comments={comment_limit}")
    print("=" * 55)

    # Fetch account_id for logging context
    account_id = None
    try:
        from app.database import SessionLocal
        from app.models import Campaign
        from app.services.logger import log_activity
        db = SessionLocal()
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        if campaign and campaign.linkedin_account_id:
            account_id = campaign.linkedin_account_id
            print(f"  [runner] Campaign linked to account_id={account_id}")
        db.close()
    except Exception as exc:
        print(f"  [runner] Could not fetch account_id for campaign: {exc}")
        account_id = campaign_id  # Fallback to campaign_id

    # Log campaign_started
    if account_id:
        log_activity(campaign_id, account_id, "campaign_started", f"campaign_{campaign_id}", "running")

    # Fetch pending leads
    leads = fetch_leads(campaign_id)
    if not leads:
        print(f"  [runner] WARNING: No valid leads with LinkedIn URL found for campaign {campaign_id}.")
        print(f"  [runner] Ensure leads are created with campaign_id={campaign_id} and a valid linkedin_url.")
        print(f"  [runner] Campaign will NOT be marked completed — add leads and re-run.")
        if account_id:
            log_activity(campaign_id, account_id, "campaign_no_leads", f"campaign_{campaign_id}", "warning")
        sys.exit(2)  # exit code 2 = no leads (not an error; caller must NOT mark completed)

    print(f"  [runner] {len(leads)} pending leads found.")

    # account_id already fetched above for logging context

    # Start browser, optionally loading saved session for this account
    browser, page = start_browser(account_id=account_id)
    connections = 0
    messages = 0
    total_likes = 0
    total_comments = 0

    try:
        for lead in leads:
            lead_id = lead["id"]
            name = lead.get("name") or f"lead_{lead_id}"
            url = lead["linkedin_url"]

            print(f"\n  ── {name} ({url})")

            # Stop processing more leads if the connection limit (primary action) is reached
            if connection_limit is not None and connection_limit > 0 and connections >= connection_limit:
                print(f"  [runner] Connection limit reached ({connection_limit}), stopping.")
                break

            try:
                # STEP 1: Visit profile
                visit_profile(page, url)
                if account_id:
                    log_activity(campaign_id, account_id, "profile_visited", url, "success")
                update_lead(lead_id, "pending", "profile_visited")
                print(f"  ✓ profile_visited")

                # STEP 2: Like recent posts (warm-up engagement) — skip if like_limit == 0
                if like_limit != 0:
                    likes_remaining = (like_limit - total_likes) if like_limit is not None else 2
                    max_likes_this_lead = min(2, likes_remaining) if like_limit is not None else 2
                    if max_likes_this_lead > 0:
                        likes = like_recent_posts(page, url, max_likes=max_likes_this_lead)
                        for _ in range(likes):
                            if account_id:
                                log_activity(campaign_id, account_id, "post_liked", url, "success")
                        if likes > 0:
                            update_lead(lead_id, "pending", "post_liked")
                            print(f"  ✓ {likes} post(s) liked")
                        else:
                            print(f"  ~ no posts liked (none found or already liked)")
                        total_likes += likes
                    else:
                        print(f"  ~ like limit reached ({like_limit}), skipping likes")
                else:
                    print(f"  ~ like_limit=0, likes disabled")

                time.sleep(random.uniform(5.0, 10.0))

                # STEP 3: Comment on recent posts — skip if comment_limit == 0
                if comment_limit != 0:
                    comments_remaining = (comment_limit - total_comments) if comment_limit is not None else 2
                    max_comments_this_lead = min(2, comments_remaining) if comment_limit is not None else 2
                    if max_comments_this_lead > 0:
                        comments_made = comment_on_lead_posts(page, url, max_comments=max_comments_this_lead)
                        for _ in range(comments_made):
                            if account_id:
                                log_activity(campaign_id, account_id, "post_commented", url, "success")
                        if comments_made > 0:
                            update_lead(lead_id, "pending", "post_commented")
                            print(f"  ✓ {comments_made} post(s) commented")
                        else:
                            print(f"  ~ no comments posted (no comment buttons found)")
                        total_comments += comments_made
                    else:
                        print(f"  ~ comment limit reached ({comment_limit}), skipping comments")
                else:
                    print(f"  ~ comment_limit=0, comments disabled")

                time.sleep(random.uniform(5.0, 10.0))

                # STEP 4: Send connection request — skip if connection_limit == 0
                if connection_limit == 0:
                    print(f"  ~ connection_limit=0, connections disabled — skipping lead")
                    continue

                effective_template = message_template or DEFAULT_MESSAGE
                def _fmt(t):
                    return (
                        t.replace("{{name}}", name)
                         .replace("{name}", name)
                         .replace("{{company}}", lead.get("company") or "")
                         .replace("{company}", lead.get("company") or "")
                    )
                note = _fmt(effective_template)[:300]

                conn_ok = send_connection(page, url, note)

                if conn_ok:
                    connections += 1
                    if account_id:
                        log_activity(campaign_id, account_id, "connection_sent", url, "success")
                    update_lead(lead_id, "connection_sent", "connection_sent")
                    print(f"  ✓ connection_sent (with note)")
                else:
                    if account_id:
                        log_activity(campaign_id, account_id, "action_failed", url, "failed")
                    update_lead(lead_id, "pending", "action_failed")
                    print(f"  ✗ connection failed — continuing")
                    continue

                # Small delay so LinkedIn doesn't flag consecutive actions
                time.sleep(random.uniform(5.0, 10.0))

                # STEP 5: Send DM message — skip if message_limit == 0 or limit reached
                if message_limit == 0:
                    print(f"  ~ message_limit=0, messages disabled")
                elif message_limit is not None and messages >= message_limit:
                    print(f"  ~ message limit reached ({message_limit}), skipping message")
                else:
                    full_message = _fmt(effective_template)
                    msg_ok = send_message(page, url, full_message)
                    if msg_ok:
                        messages += 1
                        if account_id:
                            log_activity(campaign_id, account_id, "message_sent", url, "success")
                        update_lead(lead_id, "contacted", "message_sent")
                        print(f"  ✓ message_sent")
                    else:
                        if account_id:
                            log_activity(campaign_id, account_id, "message_attempted", url, "pending")
                        update_lead(lead_id, "contacted", "connection_sent")
                        print(f"  ~ message not sent (likely pending acceptance — logged as message_attempted)")

                # Human-like delay between leads
                delay = random.uniform(15.0, 30.0)
                print(f"  Waiting {delay:.0f}s before next lead...")
                time.sleep(delay)

            except Exception as exc:
                print(f"  [runner] Error processing lead {name}: {exc}")
                if account_id:
                    log_activity(campaign_id, account_id, "action_failed", url, f"error:{str(exc)[:80]}")
                continue  # never stop for a single lead failure

    finally:
        browser.close()

    if account_id:
        log_activity(campaign_id, account_id, "campaign_completed", f"campaign_{campaign_id}", "completed")
    print("\n" + "=" * 55)
    print(f"LEAD CAMPAIGN COMPLETE  |  connections={connections}  messages={messages}  likes={total_likes}  comments={total_comments}")
    print("=" * 55)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LinkedIn Lead Campaign Runner")
    parser.add_argument("--campaign-id",       type=int, required=True, dest="campaign_id")
    parser.add_argument("--message-template",  default="",              dest="message_template")
    parser.add_argument("--connection-limit",  type=int, default=None,  dest="connection_limit")
    parser.add_argument("--message-limit",     type=int, default=None,  dest="message_limit")
    parser.add_argument("--like-limit",        type=int, default=None,  dest="like_limit")
    parser.add_argument("--comment-limit",     type=int, default=None,  dest="comment_limit")
    args = parser.parse_args()

    run(
        campaign_id=args.campaign_id,
        message_template=args.message_template,
        connection_limit=args.connection_limit,
        message_limit=args.message_limit,
        like_limit=args.like_limit,
        comment_limit=args.comment_limit,
    )
