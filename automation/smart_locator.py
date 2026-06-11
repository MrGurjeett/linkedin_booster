import os
import time
from dotenv import load_dotenv
from openai import AzureOpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# Azure OpenAI clients
# ---------------------------------------------------------------------------
embed_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_EMBEDDING_API_KEY"),
    api_version="2023-05-15",
    azure_endpoint="https://markoai.openai.azure.com/"
)

chat_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
)

# ---------------------------------------------------------------------------
# Qdrant in-memory vector DB
# ---------------------------------------------------------------------------
qdrant = QdrantClient(":memory:")
collection_name = "dom_elements"
qdrant.recreate_collection(
    collection_name=collection_name,
    vectors_config=VectorParams(size=3072, distance=Distance.COSINE),
)


# ===================================================================
#  HELPER: scrape visible, clickable elements from the live DOM
# ===================================================================
def _scrape_elements(page):
    """Return a list of dicts with ai_id, tag, text, class, visible, enabled."""
    return page.evaluate('''() => {
        let items = [];
        let index = 0;
        const selectors = 'button, input, a, [role="button"], [role="textbox"], span, div[class*="share-box"]';
        let iterables = document.querySelectorAll(selectors);

        for (let el of iterables) {
            let text = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') || "").replace(/\\s+/g, ' ').trim();
            if (text.length < 2 || text.length > 200) continue;

            let rect = el.getBoundingClientRect();
            let visible = rect.width > 0 && rect.height > 0 && getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).display !== 'none';
            let enabled = !el.disabled;

            let id = 'ai-loc-' + index;
            el.setAttribute('data-ai-id', id);
            items.push({ ai_id: id, tag: el.tagName, text: text, class: el.className || "", visible: visible, enabled: enabled });
            index++;
        }
        return items;
    }''')


# ===================================================================
#  LAYER 1 - Primary CSS / Playwright locator
# ===================================================================
def _try_primary(page, selectors):
    """Try a list of CSS selectors; return the first visible & enabled match."""
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=2000) and loc.is_enabled(timeout=1000):
                print(f"  [OK] Layer 1 (Primary): matched selector -> {sel}")
                return loc
        except Exception:
            pass
    return None


# ===================================================================
#  LAYER 2 - Heuristic text / attribute search
# ===================================================================
def _try_heuristic(page, keywords):
    """Walk scraped elements looking for visible+enabled ones whose text contains any keyword."""
    elements = _scrape_elements(page)
    for kw in keywords:
        kw_lower = kw.lower()
        for el in elements:
            if kw_lower in el["text"].lower() and el["visible"] and el["enabled"]:
                loc = page.locator(f'[data-ai-id="{el["ai_id"]}"]')
                try:
                    loc.click(force=True, timeout=3000)
                    print(f"  [OK] Layer 2 (Heuristic): keyword '{kw}' matched -> '{el['text']}'")
                    return True
                except Exception:
                    pass
    return False


# ===================================================================
#  LAYER 3 - Vector similarity search (Qdrant + Azure Embeddings)
# ===================================================================
def _get_embeddings(texts):
    try:
        resp = embed_client.embeddings.create(
            input=texts,
            model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-large")
        )
        return [item.embedding for item in resp.data]
    except Exception as e:
        print(f"  [WARN] Embedding API error: {e}")
        return []


def _try_vector(page, query, top_k=5):
    """Embed all visible+enabled elements, find the closest match by cosine similarity."""
    elements = _scrape_elements(page)
    candidates = [el for el in elements if el["visible"] and el["enabled"]]
    if not candidates:
        return False

    texts = [f"Tag:{el['tag']} Text:{el['text']}" for el in candidates][:300]
    candidates = candidates[:300]

    embeddings = _get_embeddings(texts)
    if not embeddings:
        return False

    qdrant.recreate_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=3072, distance=Distance.COSINE),
    )
    points = [PointStruct(id=i, vector=vec, payload={"ai_id": el["ai_id"], "text": el["text"]})
              for i, (el, vec) in enumerate(zip(candidates, embeddings))]
    qdrant.upsert(collection_name=collection_name, points=points)

    q_vec = _get_embeddings([query])
    if not q_vec:
        return False

    results = qdrant.query_points(collection_name=collection_name, query=q_vec[0], limit=top_k).points

    for res in results:
        if res.score < 0.35:
            break
        target_id = res.payload["ai_id"]
        print(f"  [TARGET] Layer 3 (Vector): '{res.payload['text']}' score={res.score:.2f} -- trying click...")
        try:
            loc = page.locator(f'[data-ai-id="{target_id}"]')
            loc.click(force=True, timeout=3000)
            print(f"  [OK] Layer 3 (Vector): click succeeded!")
            return True
        except Exception as e:
            print(f"     -> click failed ({e}), trying next candidate...")
    return False


# ===================================================================
#  LAYER 4 - Ask the LLM to pick the right element
# ===================================================================
def _try_llm(page, intent):
    """Send a compact DOM snapshot to GPT and ask it which element to click."""
    elements = _scrape_elements(page)
    candidates = [el for el in elements if el["visible"] and el["enabled"]][:80]

    if not candidates:
        return False

    dom_summary = "\n".join(
        [f"ID:{el['ai_id']} TAG:{el['tag']} TEXT:{el['text'][:60]}" for el in candidates]
    )

    prompt = f"""You are a browser automation expert. I need to click an element on a LinkedIn page.

My intent: "{intent}"

Here are the visible, enabled elements on the page (ID, TAG, TEXT):
{dom_summary}

Reply with ONLY the ID value (e.g. ai-loc-5) of the single best element to click. Nothing else."""

    try:
        resp = chat_client.chat.completions.create(
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        chosen_id = resp.choices[0].message.content.strip()
        print(f"  [BOT] Layer 4 (LLM): GPT chose -> {chosen_id}")
        loc = page.locator(f'[data-ai-id="{chosen_id}"]')
        loc.click(force=True, timeout=5000)
        print(f"  [OK] Layer 4 (LLM): click succeeded!")
        return True
    except Exception as e:
        print(f"  [FAIL] Layer 4 (LLM) failed: {e}")
        return False


# ===================================================================
#  PUBLIC API - hybrid_click
# ===================================================================
def hybrid_click(page, intent, primary_selectors=None, heuristic_keywords=None):
    """
    4-layer self-healing locator:
      1. Primary CSS selectors
      2. Heuristic keyword search on visible+enabled DOM
      3. Vector similarity via Qdrant + Azure Embeddings
      4. Ask GPT-4 to choose the element

    Returns True on success, False if all layers fail.
    """
    print(f"\n[HYBRID LOCATOR] intent: '{intent}'")

    # Layer 1
    if primary_selectors:
        print("  [>>] Layer 1: trying primary selectors...")
        loc = _try_primary(page, primary_selectors)
        if loc:
            try:
                loc.click(timeout=5000)
                return True
            except Exception:
                pass

    # Layer 2
    if heuristic_keywords:
        print("  [>>] Layer 2: trying heuristic keyword search...")
        if _try_heuristic(page, heuristic_keywords):
            return True

    # Layer 3
    print("  [>>] Layer 3: trying vector similarity search...")
    if _try_vector(page, intent):
        return True

    # Layer 4
    print("  [>>] Layer 4: asking LLM to identify the element...")
    if _try_llm(page, intent):
        return True

    print("  [FAIL] All 4 layers failed.")
    return False
