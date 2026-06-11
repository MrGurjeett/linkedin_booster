"""
Diagnostic script to discover LinkedIn's actual DOM selectors for:
1. Feed post containers
2. Post text elements
3. Like buttons
4. Comment buttons
"""
import time
from browser import start_browser

browser, page = start_browser()
print("Navigating to feed...")
page.goto("https://www.linkedin.com/feed/")
time.sleep(8)

# Scroll to load posts
for _ in range(3):
    page.evaluate("window.scrollBy(0, 800)")
    time.sleep(2)

print("\n" + "="*60)
print("DIAGNOSTIC: Discovering LinkedIn DOM structure")
print("="*60)

result = page.evaluate(r'''() => {
    let info = {};

    // 1. Find all likely post containers
    let containerSelectors = [
        'div[data-urn]',
        'div.feed-shared-update-v2',
        'div[class*="feed-shared"]',
        'div[class*="update-components"]',
        'article',
        'div[class*="occludable"]',
        'div[data-id]',
    ];
    info.containers = {};
    for (let sel of containerSelectors) {
        let els = document.querySelectorAll(sel);
        if (els.length > 0) {
            let sample = els[0];
            info.containers[sel] = {
                count: els.length,
                tagName: sample.tagName,
                classes: sample.className.substring(0, 100),
                attrs: Array.from(sample.attributes).map(a => a.name).join(', '),
            };
        }
    }

    // 2. Find text within posts
    let textSelectors = [
        'span.break-words',
        'div.feed-shared-text',
        'div[class*="update-components-text"]',
        'div[class*="feed-shared-text"]',
        'span[class*="break-words"]',
        'div[dir="ltr"]',
        'span[dir="ltr"]',
    ];
    info.textElements = {};
    for (let sel of textSelectors) {
        let els = document.querySelectorAll(sel);
        if (els.length > 0) {
            info.textElements[sel] = {
                count: els.length,
                sampleText: els[0].innerText.substring(0, 80),
            };
        }
    }

    // 3. Find like buttons
    let likeSelectors = [
        'button[aria-label*="Like"]',
        'button[aria-label*="like"]',
        'button.react-button__trigger',
        'button[class*="react"]',
        'button[class*="social-action"]',
        'span.reactions-react-button',
        'button[aria-label*="React"]',
        'button[aria-label*="react"]',
        'button[class*="reactions"]',
    ];
    info.likeButtons = {};
    for (let sel of likeSelectors) {
        let els = document.querySelectorAll(sel);
        if (els.length > 0) {
            let sample = els[0];
            info.likeButtons[sel] = {
                count: els.length,
                ariaLabel: sample.getAttribute('aria-label') || '',
                ariaPressed: sample.getAttribute('aria-pressed') || '',
                text: sample.innerText.substring(0, 50),
                classes: sample.className.substring(0, 100),
            };
        }
    }

    // 4. Find comment buttons
    let commentSelectors = [
        'button[aria-label*="Comment"]',
        'button[aria-label*="comment"]',
        'button:has(span)',
        'button[class*="comment"]',
    ];
    info.commentButtons = {};
    for (let sel of commentSelectors) {
        let els = document.querySelectorAll(sel);
        if (els.length > 0) {
            let sample = els[0];
            info.commentButtons[sel] = {
                count: els.length,
                ariaLabel: sample.getAttribute('aria-label') || '',
                text: sample.innerText.substring(0, 50),
            };
        }
    }

    // 5. Dump ALL buttons with aria-label (first 30)
    let allButtons = document.querySelectorAll('button[aria-label]');
    info.allAriaButtons = [];
    for (let i = 0; i < Math.min(allButtons.length, 50); i++) {
        info.allAriaButtons.push({
            label: allButtons[i].getAttribute('aria-label'),
            text: allButtons[i].innerText.substring(0, 40),
            pressed: allButtons[i].getAttribute('aria-pressed'),
        });
    }

    // 6. Find social action bars
    let socialSelectors = [
        'div[class*="social-actions"]',
        'ul[class*="social"]',
        'div[class*="social-detail"]',
        'div.feed-shared-social-actions',
    ];
    info.socialBars = {};
    for (let sel of socialSelectors) {
        let els = document.querySelectorAll(sel);
        if (els.length > 0) {
            info.socialBars[sel] = {
                count: els.length,
                html: els[0].innerHTML.substring(0, 300),
            };
        }
    }

    return info;
}''')

import json
print("\n--- CONTAINERS ---")
print(json.dumps(result.get("containers", {}), indent=2))
print("\n--- TEXT ELEMENTS ---")
print(json.dumps(result.get("textElements", {}), indent=2))
print("\n--- LIKE BUTTONS ---")
print(json.dumps(result.get("likeButtons", {}), indent=2))
print("\n--- COMMENT BUTTONS ---")
print(json.dumps(result.get("commentButtons", {}), indent=2))
print("\n--- SOCIAL BARS ---")
print(json.dumps(result.get("socialBars", {}), indent=2))
print("\n--- ALL ARIA BUTTONS (sample) ---")
for b in result.get("allAriaButtons", []):
    print(f"  label={b['label']!r:50s}  text={b['text']!r:30s}  pressed={b['pressed']}")

input("\nPress ENTER to close browser...")
browser.close()
