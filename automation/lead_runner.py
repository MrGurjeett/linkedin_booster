"""
lead_runner.py
--------------
Lead campaign runner. Called as a subprocess by the backend Celery task.

For each lead linked to the campaign:
  1. Visits the lead's LinkedIn profile URL
  2. Sends a connection request (with an optional note from message_template)
  3. Logs profile_visited, connection_sent, message_sent to PostgreSQL

Respects connection_limit, message_limit, and delay_seconds.

Usage (invoked by tasks.py):
    python lead_runner.py \
        --campaign-id 42 \
        --conn-limit 30 \
        --msg-limit 30 \
        --delay 10 \
        --message-template "Hi {name}, I'd love to connect!"
"""

import argparse
import os
import sys
import time
import random

# ── path setup ────────────────────────────────────────────────────────────────
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _here)

_backend = os.path.abspath(os.path.join(_here, "..", "linkedin-backend"))
if _backend not in sys.path:
    sys.path.insert(0, _backend)
# ─────────────────────────────────────────────────────────────────────────────

from database import init_db, log_action, log_connection_sent, is_connection_sent
from browser import start_browser
from smart_locator import hybrid_click


# ── logging note ──────────────────────────────────────────────────────────────
# This script writes to local SQLite only. Backend logging is handled by
# campaign_jobs.py (the parent process) which calls log_activity() directly.
# ─────────────────────────────────────────────────────────────────────────────
_campaign_id: int | None = None


def _log(action: str, target: str, status: str = "success") -> None:
    """Write to local SQLite database only (backend handles remote logging)."""
    log_action(action, target)
# ─────────────────────────────────────────────────────────────────────────────


def _visit_profile(page, url: str) -> None:
    """Navigate to a LinkedIn profile and simulate reading it."""
    page.goto(url)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    time.sleep(random.uniform(2.5, 4.0))
    page.evaluate("window.scrollBy(0, 400)")
    time.sleep(random.uniform(1.0, 2.0))
    page.evaluate("window.scrollBy(0, 400)")
    time.sleep(random.uniform(1.0, 2.0))


def _send_connection_with_note(page, profile_url: str, note: str | None) -> bool:
    """
    Navigate to a profile, click Connect, optionally add a note, then Send.
    Returns True if the connection request was submitted.
    """
    try:
        page.goto(profile_url)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        time.sleep(random.uniform(2.5, 3.5))

        # ── Try Connect directly ──────────────────────────────────────────────
        clicked = hybrid_click(
            page,
            intent="Connect button to send a LinkedIn connection request to this person",
            primary_selectors=[
                'button:has-text("Connect"):visible',
                'button[aria-label*="connect" i]:visible',
            ],
            heuristic_keywords=["Connect"],
        )

        if not clicked:
            # Connect might be under the "More" menu
            hybrid_click(
                page,
                intent="More actions button or dropdown menu on LinkedIn profile",
                primary_selectors=[
                    'button:has-text("More"):visible',
                    'button[aria-label="More actions"]:visible',
                ],
                heuristic_keywords=["More"],
            )
            time.sleep(random.uniform(1.2, 2.0))
            clicked = hybrid_click(
                page,
                intent="Connect option in the dropdown menu",
                heuristic_keywords=["Connect"],
            )

        if not clicked:
            print(f"  [lead_runner] Connect button not found on: {profile_url}")
            return False

        time.sleep(random.uniform(1.5, 2.5))

        # ── Add a note (= the message) if provided ────────────────────────────
        if note:
            added = hybrid_click(
                page,
                intent="Add a note button to include a personal message with the connection request",
                primary_selectors=[
                    'button:has-text("Add a note"):visible',
                    'button[aria-label*="note" i]:visible',
                ],
                heuristic_keywords=["Add a note", "Add note"],
            )
            if added:
                time.sleep(random.uniform(0.8, 1.5))
                # LinkedIn note box is a <textarea name="message">
                note_box = page.query_selector('textarea[name="message"]')
                if note_box:
                    note_box.fill(note[:300])  # LinkedIn cap is 300 chars
                    time.sleep(random.uniform(0.5, 1.0))

        # ── Submit ────────────────────────────────────────────────────────────
        sent = hybrid_click(
            page,
            intent="Send now button to confirm and submit the connection request",
            primary_selectors=[
                'button:has-text("Send without a note"):visible',
                'button:has-text("Send"):visible',
                'button[aria-label="Send now"]:visible',
            ],
            heuristic_keywords=["Send without a note", "Send now", "Send"],
        )

        if sent:
            time.sleep(random.uniform(1.5, 2.5))
            print(f"  [lead_runner] ✓ Connection sent: {profile_url}")
            return True

        print(f"  [lead_runner] Send button not found for: {profile_url}")
        return False

    except Exception as exc:
        print(f"  [lead_runner] Error on {profile_url}: {exc}")
        return False


def run_lead_campaign(
    campaign_id: int,
    conn_limit: int,
    msg_limit: int,
    delay_sec: int,
    message_template: str,
) -> None:
    global _campaign_id
    _campaign_id = campaign_id

    init_db()

    # ── Load leads from backend DB ────────────────────────────────────────────
    from app.database import SessionLocal
    from app.models import Lead, Campaign

    db = SessionLocal()
    try:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        campaign_name = campaign.name if campaign else f"campaign_{campaign_id}"

        leads = db.query(Lead).filter(Lead.campaign_id == campaign_id).all()
        lead_data = [
            {
                "id": l.id,
                "name": l.name or f"lead_{l.id}",
                "linkedin_url": l.linkedin_url,
            }
            for l in leads
            if l.linkedin_url
        ]
    finally:
        db.close()

    if not lead_data:
        _log("campaign_skipped", campaign_name, "no_leads")
        print(f"  [lead_runner] No leads with LinkedIn URL found for campaign {campaign_id}.")
        return

    print("\n" + "=" * 55)
    print(
        f"LEAD CAMPAIGN  |  campaign={campaign_name!r}"
        f"  leads={len(lead_data)}  conn_limit={conn_limit}"
    )
    print("=" * 55)

    browser, page = start_browser()

    try:
        _log("campaign_started", campaign_name, "running")

        connections_sent = 0
        messages_sent = 0

        for lead in lead_data:
            if connections_sent >= conn_limit:
                _log("campaign_stopped", lead["name"], "limit_reached")
                print(f"  [lead_runner] Connection limit ({conn_limit}) reached.")
                break

            url = lead["linkedin_url"]
            target = lead["name"]

            print(f"\n  Processing: {target} — {url}")

            # Skip if already in local SQLite history
            if is_connection_sent(url):
                print(f"  Skipping (already sent): {url}")
                continue

            try:
                # Visit profile
                _visit_profile(page, url)
                _log("profile_visited", target, "success")

                # Personalise note
                note = None
                if message_template and messages_sent < msg_limit:
                    note = message_template.replace("{name}", target).replace(
                        "{company}", lead.get("company", "")
                    )

                # Send connection
                success = _send_connection_with_note(page, url, note)

                if success:
                    log_connection_sent(url)
                    _log("connection_sent", target, "success")
                    connections_sent += 1

                    if note:
                        _log("message_sent", target, "success")
                        messages_sent += 1

                    # Update lead status
                    db2 = SessionLocal()
                    try:
                        lead_row = db2.query(Lead).filter(Lead.id == lead["id"]).first()
                        if lead_row:
                            lead_row.status = "contacted"
                            db2.commit()
                    finally:
                        db2.close()
                else:
                    _log("connection_sent", target, "failed")

            except Exception as exc:
                _log("profile_visited", target, f"error:{str(exc)[:80]}")
                print(f"  [lead_runner] Error on lead {target}: {exc}")

            if delay_sec > 0:
                print(f"  Waiting {delay_sec}s...")
                time.sleep(delay_sec)

        _log("campaign_completed", campaign_name, "completed")
        print("\n" + "=" * 55)
        print(
            f"LEAD CAMPAIGN COMPLETE  |  "
            f"connections={connections_sent}  messages={messages_sent}"
        )
        print("=" * 55)

    finally:
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LinkedIn Lead Campaign Runner")
    parser.add_argument("--campaign-id",       type=int, required=True, dest="campaign_id")
    parser.add_argument("--conn-limit",         type=int, default=50,   dest="conn_limit")
    parser.add_argument("--msg-limit",          type=int, default=50,   dest="msg_limit")
    parser.add_argument("--delay",              type=int, default=10)
    parser.add_argument("--message-template",   default="",             dest="message_template")
    args = parser.parse_args()

    run_lead_campaign(
        campaign_id=args.campaign_id,
        conn_limit=args.conn_limit,
        msg_limit=args.msg_limit,
        delay_sec=args.delay,
        message_template=args.message_template,
    )
