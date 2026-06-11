import os
import time
import random
from dotenv import load_dotenv
from openai import AzureOpenAI
from smart_locator import hybrid_click
from database import (log_action, log_commented_post, is_post_commented,
                      get_today_action_count)
from config_loader import get_delays
try:
    from safety_check import get_allowed_count
except ImportError:
    get_allowed_count = lambda campaign_id, action_key, campaign_limit: campaign_limit

load_dotenv(override=True)

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
)


def generate_comment(post_text):
    """Use Azure OpenAI to generate a professional LinkedIn comment."""
    prompt = f"""Write a professional LinkedIn comment.
Keep it 1-2 lines. Be genuine, insightful, and add value.
Do NOT use hashtags. Do NOT start with "Great post".

Post:
{post_text}
"""
    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1"),
        messages=[
            {"role": "system", "content": "You are an expert at writing engaging LinkedIn comments that spark conversation."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.8
    )
    return response.choices[0].message.content.strip()


def auto_comment_on_feed(page, max_comments=None, campaign_id=None):
    """
    Scroll through the LinkedIn feed, read posts, generate AI comments,
    and post them using the Hybrid AI Locator.
    """
    delays = get_delays()
    campaign_limit = max_comments or 5

    # Safety layer: enforce campaign progress + global daily limit
    remaining = get_allowed_count(campaign_id, "comment", campaign_limit)

    if remaining <= 0:
        print(f"Comment cap reached (campaign limit or daily limit). Skipping.")
        return

    total_commented = 0

    print(f"\n=== Auto-Comment Session (target: {remaining} comments) ===")
    page.goto("https://www.linkedin.com/feed/")
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except:
        pass
    time.sleep(5)

    # Scroll a few times to load more posts
    for _ in range(3):
        page.evaluate("window.scrollBy(0, 800)")
        time.sleep(2)

    # Extract post data from the feed using resilient selectors
    # LinkedIn now uses obfuscated class names, so we find posts by locating
    # the "Open control menu for post by" aria-label buttons (one per post),
    # then walking up to the post container and extracting text.
    posts_data = page.evaluate('''() => {
        let posts = [];
        // Strategy: find reaction buttons — each one belongs to a unique post
        let reactionBtns = document.querySelectorAll('button[aria-label*="Reaction button state"]');
        for (let btn of reactionBtns) {
            // Walk up to the nearest ancestor that looks like a post container
            let container = btn.closest('[data-urn], article') || btn.parentElement?.parentElement?.parentElement?.parentElement?.parentElement?.parentElement;
            if (!container) continue;
            // Grab all text in the container (will include post author, text, etc.)
            let allText = container.innerText || "";
            // Try to isolate the post body — take a middle chunk
            let lines = allText.split("\\n").filter(l => l.trim().length > 20);
            let bodyLines = lines.slice(1); // skip first line (usually author name)
            let text = bodyLines.join("\\n").substring(0, 500).trim();
            if (text.length > 30) {
                let urn = container.getAttribute('data-urn') || container.getAttribute('data-id') || text.substring(0, 80);
                let id = 'ai-post-' + posts.length;
                container.setAttribute('data-ai-post-id', id);
                posts.push({
                    ai_post_id: id,
                    text: text,
                    urn: urn
                });
            }
        }
        return posts.slice(0, 15);
    }''')

    print(f"  Found {len(posts_data)} posts in feed")

    for post in posts_data:
        if total_commented >= remaining:
            break

        post_id = post["urn"]
        if is_post_commented(post_id):
            continue

        post_text = post["text"]
        print(f"\n  --- Post preview: {post_text[:80]}...")

        # Generate AI comment
        try:
            comment_text = generate_comment(post_text)
            print(f"  AI Comment: {comment_text}")
        except Exception as e:
            print(f"  Error generating comment: {e}")
            continue

        # Scroll the post into view
        try:
            post_container = page.locator(f'[data-ai-post-id="{post["ai_post_id"]}"]')
            post_container.scroll_into_view_if_needed()
            time.sleep(2)
        except:
            continue

        # Click the "Comment" button on this specific post
        success = _comment_on_post(page, post, comment_text)
        if success:
            total_commented += 1
            log_commented_post(post_id, comment_text)
            log_action("comment", post_text[:80])
            print(f"  [{total_commented}/{remaining}] Comment posted!")

            delay = random.randint(delays["min_seconds"], delays["max_seconds"])
            print(f"  Sleeping {delay}s (anti-detection)...")
            time.sleep(delay)

    print(f"\nComment session complete. Posted {total_commented} comments.")


def _comment_on_post(page, post, comment_text):
    """Click Comment button, type the AI comment, and submit it."""
    try:
        # Find the Comment button within or near this post
        post_container = page.locator(f'[data-ai-post-id="{post["ai_post_id"]}"]')

        # Try clicking Comment button inside the post container
        comment_btn = post_container.locator('button:has-text("Comment"), button[aria-label*="Comment"]').first
        try:
            comment_btn.click(timeout=3000)
        except:
            # Fallback: use hybrid locator near the post
            hybrid_click(
                page,
                intent="Comment button to open the comment input box on this LinkedIn post",
                heuristic_keywords=["Comment"]
            )

        time.sleep(2)

        # Find the comment text box
        comment_box = None
        comment_selectors = [
            'div.ql-editor[data-placeholder*="Add a comment"]',
            'div[role="textbox"][aria-label*="comment" i]',
            'div[role="textbox"][aria-label*="Text editor"]',
            'div.comments-comment-box__form div.ql-editor',
            'div[aria-placeholder*="Add a comment"]',
            'div[contenteditable="true"][role="textbox"]',
        ]
        for sel in comment_selectors:
            try:
                loc = page.locator(sel).last
                if loc.is_visible(timeout=2000):
                    comment_box = loc
                    break
            except:
                pass

        if not comment_box:
            # Use hybrid locator as fallback
            hybrid_click(
                page,
                intent="Comment text input box where I can type my comment",
                heuristic_keywords=["Add a comment", "comment"]
            )
            time.sleep(1)
            page.keyboard.insert_text(comment_text)
        else:
            comment_box.click()
            time.sleep(1)
            page.keyboard.insert_text(comment_text)

        time.sleep(1)

        # Attempt to submit the comment
        submitted = hybrid_click(
            page,
            intent="Submit or Post comment button to publish my comment",
            primary_selectors=[
                'button.comments-comment-box__submit-button:enabled',
                'button[aria-label="Post comment"]:enabled',
                'button:has-text("Post"):enabled',
            ],
            heuristic_keywords=["Post"]
        )

        if submitted:
            time.sleep(2)
            return True
        else:
            # Try pressing Enter as last resort
            page.keyboard.press("Enter")
            time.sleep(2)
            return True

    except Exception as e:
        print(f"  Error commenting: {e}")
        return False