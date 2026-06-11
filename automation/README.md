# LinkedIn AI Growth Agent

An autonomous LinkedIn growth framework powered by **Azure OpenAI** and **Playwright** browser automation. It generates viral posts, likes feed content, comments with AI-crafted replies, sends connection requests, and visits profiles — all on a configurable daily schedule with built-in safety limits.

## Features

| Feature | Description |
|---------|-------------|
| **AI Post Generation** | GPT-4.1 writes viral LinkedIn posts tailored to your niche |
| **Auto-Like** | Scrolls the feed and likes posts from your network |
| **Auto-Comment** | Reads posts, generates contextual AI comments, and submits them |
| **Auto-Connect** | Searches by keywords and sends targeted connection requests |
| **Profile Visitor** | Visits profiles to boost your visibility and trigger reciprocal views |
| **Hybrid AI Locator** | 4-layer self-healing DOM locator (CSS → Heuristic → Vector DB → LLM) |
| **Central Config** | One YAML file controls schedule, limits, delays, and keywords |
| **Deduplication** | SQLite tracks all actions to prevent duplicate interactions |
| **Daily + Session Caps** | Two-layer protection: per-session caps and daily hard limits |

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌───────────────┐
│ scheduler.py│────▶│  config.yaml     │     │  .env         │
│  (cron-like)│     │  (all settings)  │     │  (credentials)│
└──────┬──────┘     └──────────────────┘     └───────────────┘
       │
       ├──▶ post_generator.py ──▶ viral_post_engine.py (Azure OpenAI)
       ├──▶ auto_like.py
       ├──▶ comment.py (Azure OpenAI for comment generation)
       ├──▶ connect.py
       └──▶ profile_visitor.py
              │
              ▼
       ┌──────────────┐     ┌──────────────────┐
       │  browser.py  │────▶│ smart_locator.py  │
       │ (Playwright) │     │ (Hybrid AI Locator│
       └──────────────┘     │  + Qdrant VectorDB│
              │              └──────────────────┘
              ▼
       ┌──────────────┐
       │ database.py  │  (SQLite: activity.db)
       └──────────────┘
```

## File Structure

```
automation/
├── scheduler.py          # Config-driven daily scheduler
├── browser.py            # Playwright browser launch + LinkedIn auto-login
├── smart_locator.py      # 4-layer Hybrid AI Locator engine
├── post_generator.py     # Post creation + publishing orchestrator
├── viral_post_engine.py  # Azure OpenAI post content generator
├── auto_like.py          # Auto-like feed posts
├── comment.py            # AI comment generation + posting
├── connect.py            # Search & auto-connect
├── profile_visitor.py    # Auto-visit profiles
├── database.py           # SQLite tracking & deduplication
├── config_loader.py      # YAML config parser
├── config.yaml           # Central configuration (limits, schedule, keywords)
├── trend_detector.py     # Trending topic selection
├── requirements.txt      # Python dependencies
├── .env                  # Credentials (not committed)
└── README.md
```

## Setup

### 1. Prerequisites

- Python 3.10+
- An Azure OpenAI resource with deployed models

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install
```

### 3. Create `.env`

```env
# Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your_api_key
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4.1
AZURE_OPENAI_EMBEDDING_API_KEY=your_embedding_key
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-large
AZURE_OPENAI_API_VERSION=2024-10-21

# LinkedIn
LINKEDIN_EMAIL=your_email@example.com
LINKEDIN_PASSWORD=your_password
```

### 4. Configure `config.yaml`

All operational settings are in one file:

```yaml
daily_limits:
  posts: 2
  likes: 15
  comments: 15
  connections: 10
  profile_visits: 15

# --- Per-session caps (max actions in a single session) -----
per_session:
  posts: 1
  likes: 8
  comments: 5
  connections: 5
  profile_visits: 5

# --- Delays between actions (seconds) ----------------------
delays:
  min_seconds: 45
  max_seconds: 150

# --- Target keywords for search-based features -------------
keywords:
  - QA Automation
  - AI Testing
  - Software Testing
  - Test Automation
  - AI Agents

# --- Location filter ----------------------------------------
location: India
```

### 5. Run

```bash
# Start the scheduled agent (runs continuously)
python scheduler.py

# Or test all features once
python test_all_features.py

# Or generate & publish a single post
python post_generator.py
```

## Hybrid AI Locator (Self-Healing Selectors)

LinkedIn frequently changes its DOM structure, breaking traditional CSS selectors. The framework uses a 4-layer fallback system:

| Layer | Method | Description |
|-------|--------|-------------|
| 1 | **Primary CSS** | Fast, standard Playwright selectors |
| 2 | **Heuristic Keywords** | Scans all visible elements for matching text |
| 3 | **Vector Similarity** | Embeds DOM elements via Azure OpenAI + Qdrant, finds closest match |
| 4 | **LLM Selection** | Sends candidate elements to GPT-4 to pick the right one |

Each layer fires only if the previous one fails, keeping execution fast while remaining resilient.

## Safety

- **Daily limits** prevent exceeding LinkedIn's unofficial thresholds
- **Per-session caps** spread activity across the day
- **Random delays** (45–150s) between actions mimic human behavior
- **Deduplication** via SQLite prevents double-liking, double-commenting, re-visiting profiles, or re-sending connection requests
- Runs in **headful browser** mode so you can monitor activity

### Recommended Safe Limits

| Action | Conservative | Moderate | Aggressive (risky) |
|--------|-------------|----------|-------------------|
| Connections/day | ≤ 10 | ≤ 15 | 20+ |
| Comments/day | ≤ 10 | ≤ 20 | 30+ |
| Likes/day | ≤ 15 | ≤ 25 | 40+ |
| Posts/day | 1 | 2 | 3+ |
| Profile visits/day | ≤ 15 | ≤ 25 | 40+ |

## License

For personal use only. Use responsibly and respect LinkedIn's Terms of Service.