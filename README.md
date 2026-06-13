# LinkedIn Booster - AI-Powered Growth Automation Platform

<div align="center">

![LinkedIn Booster](https://img.shields.io/badge/LinkedIn-Automation-blue?logo=linkedin)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi)
![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat&logo=next.js)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat&logo=postgresql)
![Playwright](https://img.shields.io/badge/Playwright-45ba4b?style=flat&logo=playwright)

**An enterprise-grade LinkedIn automation platform with AI-powered engagement, intelligent prospect targeting, and autonomous campaign management.**

[Features](#features) • [Architecture](#architecture) • [Getting Started](#getting-started) • [LLM Integration](#llm-integration) • [Deployment](#deployment)

</div>

---

## Overview

LinkedIn Booster is a sophisticated full-stack automation platform that empowers growth teams to scale LinkedIn engagement intelligently. Powered by **Azure OpenAI**, the platform generates contextually-aware content, identifies high-value prospects, recommends optimal engagement strategies, and manages multi-channel campaigns—all while maintaining compliance and preventing account restrictions.

**Use Cases:**
- 📈 Sales Development: Automated lead generation and warm outreach at scale
- 🎯 Thought Leadership: AI-assisted content generation and community building
- 💼 Business Development: Intelligent prospect identification and relationship nurturing
- 📊 Influencer Growth: Viral content generation with AI optimization

---

## Features

### Core Automation Capabilities

| Feature | Description | AI-Enhanced |
|---------|-------------|:---:|
| **AI Post Generation** | Generate viral LinkedIn posts optimized for your niche and industry trends | ✅ |
| **Intelligent Auto-Like** | Like relevant feed content from target audiences based on keyword matching | ✅ |
| **AI-Powered Comments** | Read posts and generate contextual, personalized comments using LLM | ✅ |
| **Smart Connection Requests** | Send targeted connection requests with AI-crafted personalized messages | ✅ |
| **Profile Intelligence** | Analyze and visit high-value profiles; get engagement recommendations | ✅ |
| **Campaign Management** | Create, monitor, and optimize multiple concurrent campaigns | ✅ |
| **Daily Safety Limits** | Prevent account restrictions with granular per-action daily caps | — |
| **Session Management** | Persistent LinkedIn sessions eliminate login delays on every run | — |
| **Activity Analytics** | Real-time dashboards showing engagement metrics, trends, and ROI | — |
| **Scheduled Workflows** | YAML-based scheduling for fully autonomous operation | — |

### Intelligence Layers

#### 🧠 **LLM-Powered Message Generation**
- **AI Comment Generation**: Reads post content, analyzes sentiment/industry context, generates human-like comments using Azure OpenAI GPT-4
- **Message Personalization**: Creates custom connection messages based on prospect profile (company, role, keywords)
- **Viral Post Creation**: Generates LinkedIn-optimized posts with engagement hooks, hashtags, and call-to-actions
- **Multi-language Support**: Adapts messaging to prospect's language and cultural context

#### 🎯 **Prospect Targeting Intelligence**
- **Keyword-Based Discovery**: Searches for prospects matching configurable industry keywords
- **Profile Analysis**: Uses AI to analyze prospect profiles and identify collaboration opportunities
- **Engagement Score Prediction**: Predicts likelihood of positive response before reaching out
- **Industry Trend Alignment**: AI recommends messaging based on current industry trends

#### 📊 **Engagement Recommendations**
- **Optimal Timing**: Analyzes when prospects are most active and recommends best times to engage
- **Message Type Suggestions**: AI recommends whether to use connection request, message, or comment
- **Content Relevance**: Suggests topics and angles most likely to resonate with target audience
- **Campaign Performance Insights**: Provides recommendations to improve campaign effectiveness

#### ⚙️ **Campaign Management Enablement**
- **Smart Limits Management**: AI-optimized action limits based on engagement history and account health
- **A/B Testing Support**: Manage variants of messages and measure performance across campaigns
- **Automation Intelligence**: Real-time suggestions to pause/adjust campaigns based on response patterns
- **Compliance Monitoring**: Automatically flags risky behavior patterns and prevents violations
- **ROI Tracking**: Detailed analytics on conversions, reply rates, and business impact per campaign

---

## Technology Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Task Queue**: Celery + Redis
- **Authentication**: JWT (python-jose + passlib/bcrypt)
- **AI/LLM**: Azure OpenAI API (GPT-4 for message generation)
- **Vector Database**: Qdrant (for intelligent element location and semantic search)

### Frontend
- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS v4
- **UI Components**: shadcn/ui + Radix UI + Lucide React
- **Charts**: Recharts (analytics dashboard)
- **State Management**: React Hooks + localStorage

### Automation Agent
- **Browser Automation**: Playwright (headless Chromium)
- **Element Locator**: Hybrid AI-powered smart locator (CSS → Heuristic → Vector → LLM)
- **Session Management**: Persistent browser storage state
- **Configuration**: YAML-based declarative config
- **Safety Layer**: Real-time limit checking against backend

### Deployment
- **Containerization**: Docker + Docker Compose
- **Reverse Proxy**: Nginx (for SSL, routing, WebSocket support)
- **VNC Stack**: Xvfb + x11vnc + websockify (for browser UI streaming)

---

## Architecture

### System Design

```
┌─────────────────────────────────────────────────────────────────┐
│                     LinkedIn Booster Platform                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌────────────────────────┐    ┌──────────────────────────────┐ │
│  │   Frontend (Next.js)   │    │    Backend API (FastAPI)     │ │
│  │   Dashboard & UI       │◀──▶│    - Auth & User Mgmt        │ │
│  │   - Campaigns          │    │    - Campaign CRUD           │ │
│  │   - Analytics          │    │    - Lead Management         │ │
│  │   - Account Connect    │    │    - Activity Logging        │ │
│  │   - Settings           │    │    - Real-time Safety Checks │ │
│  │   - Remote Browser     │    │    - WebSocket: Browser Gate │ │
│  └────────────────────────┘    └───────────┬──────────────────┘ │
│                                             │                    │
│                                   ┌─────────▼──────────┐         │
│                                   │   PostgreSQL DB    │         │
│                                   │   - Users          │         │
│                                   │   - Campaigns      │         │
│                                   │   - Leads          │         │
│                                   │   - Activity Logs  │         │
│                                   │   - Accounts       │         │
│                                   └────────────────────┘         │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │              Automation Agent (Python)                      │ │
│  │                                                              │ │
│  │  ┌─────────┐  ┌──────────┐  ┌────────────┐  ┌───────────┐ │ │
│  │  │Scheduler│─▶│Post Gen  │  │Auto-Like   │  │Comment    │ │ │
│  │  │(cron)   │  │(LLM)     │  │(AI-filtered)  │Gen(LLM)   │ │ │
│  │  └─────────┘  └──────────┘  └────────────┘  └───────────┘ │ │
│  │                                                              │ │
│  │  ┌──────────┐  ┌────────────┐  ┌──────────────────────┐   │ │
│  │  │Connect   │  │Profile     │  │Smart Locator         │   │ │
│  │  │Requests  │  │Visitor     │  │(CSS→Heuristic→Vector)   │ │
│  │  │(LLM msg) │  │            │  │                      │   │ │
│  │  └──────────┘  └────────────┘  └──────────────────────┘   │ │
│  │          ▲                                                   │ │
│  │          └────────────────────┬────────────────────────────┘ │
│  │                               │                               │
│  │                     ┌─────────▼────────┐                     │
│  │                     │  Browser Engine  │                     │
│  │                     │  (Playwright)    │                     │
│  │                     │  + Sessions      │                     │
│  │                     └──────────────────┘                     │
│  └────────────────────────────────────────────────────────────┘ │
│                               │                                  │
│                    ┌──────────▼─────────┐                       │
│                    │ Azure OpenAI (LLM) │                       │
│                    │ - Message Gen      │                       │
│                    │ - Post Creation    │                       │
│                    │ - Sentiment Anal.  │                       │
│                    └────────────────────┘                       │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

### Data Flow

```
1. USER CREATES CAMPAIGN
   Frontend → Backend API → PostgreSQL (campaign stored)
                          → Celery Task Queue

2. AUTOMATION EXECUTES
   Scheduler → Safety Check (Backend API) → Agent Actions
   Agent → LinkedIn (via Playwright) → Activity Logger (POST /logs)
        → Backend: Updates campaign progress

3. USER VIEWS ANALYTICS
   Frontend → Backend API (/dashboard/analytics) → PostgreSQL
   Backend: Aggregates activity_logs → sparklines + trends
   Frontend: Renders charts (Recharts)
```

---

## Getting Started

### Prerequisites

- **Docker** & **Docker Compose** (recommended)
- **Python 3.11+** (for local development)
- **Node.js 18+** (for frontend development)
- **PostgreSQL 15** (if running without Docker)
- **Redis 7** (for Celery task queue)
- **Azure OpenAI API Key** (for LLM features)

### Quick Start with Docker

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/linkedin-booster.git
cd linkedin-booster

# 2. Create environment file
cp .env.example .env
# Edit .env with your credentials:
# - Azure OpenAI API key
# - PostgreSQL settings
# - JWT secret
# - LinkedIn credentials (optional, can use browser login)

# 3. Start all services
docker-compose up -d

# 4. Initialize database
docker exec linkedin_backend python init_database.py

# 5. Access the platform
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/docs
# VNC Browser: http://localhost:6080/vnc.html
```

### Local Development Setup

#### Backend Setup
```bash
cd linkedin-backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql://localhost/linkedin_automation"
export REDIS_URL="redis://localhost:6379/0"
export AZURE_OPENAI_API_KEY="your-api-key"
export JWT_SECRET_KEY="your-secret"

# Initialize database
python init_database.py

# Start backend
uvicorn app.main:app --reload
```

#### Frontend Setup
```bash
cd linkedin-ui

# Install dependencies
npm install

# Set environment variables
export NEXT_PUBLIC_API_URL="http://localhost:8000"

# Start dev server
npm run dev
```

#### Automation Agent Setup
```bash
cd automation

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create config and .env
cp config.yaml.example config.yaml
cp .env.example .env

# Test setup
python test_all_features.py
```

---

## LLM Integration

### Azure OpenAI Configuration

The platform uses **Azure OpenAI** for all AI-powered features. Configure via environment variables:

```bash
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_ENDPOINT=https://your-instance.openai.azure.com/
AZURE_OPENAI_API_VERSION=2024-02-15-preview
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4-turbo  # or your deployment name
```

### AI Features in Detail

#### 1. **AI Message Generation** 📝

**Post Generation** (`automation/post_generator.py`):
```python
from post_generator import generate_post
from openai import AzureOpenAI

# LLM creates viral posts optimized for engagement
post = generate_post(
    topic="AI in Sales",
    industry="SaaS",
    tone="professional_yet_engaging",
    keywords=["AI", "automation", "sales enablement"]
)
# Output: Full LinkedIn post with hashtags, emojis, CTAs
```

**Features:**
- Analyzes trending topics in target industry
- Generates multiple variants for A/B testing
- Optimizes for LinkedIn algorithm (length, hashtags, timing)
- Includes engagement hooks and call-to-actions

**Comment Generation** (`automation/comment.py`):
```python
from comment import generate_comment
from openai import AzureOpenAI

# LLM generates contextual comments on feed posts
comment = generate_comment(
    post_content="Just shipped our new feature...",
    post_author_role="CTO",
    user_niche="Sales Tech",
    sentiment="positive"
)
# Output: Human-like, contextual comment ready to post
```

**Features:**
- Reads post content and author context
- Generates comments matching post sentiment and tone
- Avoids generic/spammy language patterns
- Includes relevant emoji and formatting
- Personality-aware (adapts to your voice)

**Connection Message Personalization** (`automation/connect.py`):
```python
from connect import generate_connection_message
from openai import AzureOpenAI

# LLM personalizes outreach based on prospect profile
message = generate_connection_message(
    prospect_name="John Doe",
    prospect_role="VP Engineering",
    prospect_company="TechCorp",
    prospect_interests=["AI", "backend systems"],
    your_value_prop="Sales automation solutions"
)
# Output: Warm, personalized connection message
```

**Features:**
- Mentions prospect's company or recent activity
- Highlights relevant commonalities
- Explains mutual value proposition
- Avoids templated language
- Respects LinkedIn's character limits

#### 2. **Prospect Intelligence & Targeting** 🎯

**Engagement Scoring**:
- LLM analyzes prospect's recent posts, engagement patterns
- Scores likelihood of positive response (0-100%)
- Recommends best time and channel to contact
- Predicts conversion probability

**Profile Analysis**:
- Extracts key information from LinkedIn profiles
- Identifies industry trends and pain points
- Suggests relevant topics for engagement
- Flags high-value prospects automatically

**Smart Keyword Matching**:
```yaml
# config.yaml
keywords:
  - "AI in Sales"
  - "Sales Automation"
  - "Revenue Operations"
  - "Go-to-Market Strategy"
```
Agent searches these keywords, LLM filters results for relevance before engagement.

#### 3. **Engagement Recommendations** 💡

**Campaign Optimization**:
- Analyzes campaign performance in real-time
- Recommends when to adjust daily limits
- Suggests pausing underperforming actions
- Identifies best-performing message variants

**Content Insights**:
- Tracks which post topics generate highest engagement
- Recommends optimal posting times
- Suggests content themes based on audience response
- A/B testing analysis and winner selection

**Response Analysis**:
- Analyzes incoming messages and connection acceptances
- Suggests follow-up messages
- Routes high-intent prospects to sales team
- Identifies patterns in successful conversations

#### 4. **Campaign Management Enablement** ⚙️

**Intelligent Limit Optimization**:
```python
# Backend suggests limits based on account health
GET /api/dashboard/recommendations
{
  "suggested_daily_connections": 15,  # Was 10, account healthy
  "suggested_daily_messages": 45,     # Was 40, good engagement
  "suggested_daily_comments": 25,     # Was 20, high-quality responses
  "risk_assessment": "low",
  "reasoning": "Strong acceptance rates, no warning signs"
}
```

**Campaign Cloning & Variants**:
- LLM generates message variants automatically
- Creates multiple campaign versions for A/B testing
- Tracks variant performance separately
- Recommends scaling winning variants

**Compliance & Safety**:
- LLM analyzes messages for LinkedIn TOS violations
- Flags aggressive/spammy patterns
- Suggests message softening for higher acceptance
- Monitors for account restriction risks

**ROI Tracking**:
```json
{
  "campaign": "Q2 Outreach",
  "total_outreach": 500,
  "accepted_connections": 187,
  "acceptance_rate": "37.4%",
  "messages_received": 42,
  "reply_rate": "8.4%",
  "qualified_leads": 18,
  "estimated_pipeline_value": "$450K",
  "cost_per_lead": "$12.50",
  "roi": "3600%"
}
```

### API Endpoints for AI Features

```
# Get recommendations for a campaign
GET /api/campaigns/{id}/recommendations

# Generate message variant
POST /api/campaigns/{id}/generate-variant
{ "base_message": "Hi {name}...", "variant_type": "shorter" }

# Analyze campaign performance
GET /api/campaigns/{id}/performance-analysis

# Get prospect engagement prediction
POST /api/leads/{id}/engagement-score
```

---

## Campaign Types

### Lead Generation Campaign
- **Best For**: Prospecting and lead generation
- **Actions**: Connection requests, personalized messages
- **AI Features**: Smart targeting, message personalization
- **Duration**: 1-3 months for warm outreach

### Warmup Campaign
- **Best For**: Account warming and engagement boost
- **Actions**: Profile visits, likes, comments
- **AI Features**: Smart content discovery, comment generation
- **Duration**: Ongoing or 2-4 weeks before main campaign

### Standard Campaign
- **Best For**: Hybrid approach with all engagement types
- **Actions**: All (connections, messages, likes, comments, visits)
- **AI Features**: Full intelligence across all channels
- **Duration**: 2-8 weeks

---

## Configuration

### Environment Variables (.env)

```bash
# PostgreSQL
DATABASE_URL=postgresql://user:password@localhost:5432/linkedin_automation

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT
JWT_SECRET_KEY=your-very-secure-secret-key-min-32-chars

# Azure OpenAI
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_ENDPOINT=https://your-instance.openai.azure.com/
AZURE_OPENAI_API_VERSION=2024-02-15-preview
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4-turbo

# LinkedIn (optional - can use browser login)
LINKEDIN_EMAIL=your-email@example.com
LINKEDIN_PASSWORD=your-password

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000

# Security
ENABLE_INVITE_CODE=false
INVITE_CODE=optional-code

# Deployment
ENV=production
APP_VERSION=1.0.0
```

### Daily Limits (settings.yaml)

```yaml
daily_limits:
  connection_limit: 20        # Max connections per day
  message_limit: 40           # Max messages per day
  profile_visit_limit: 60     # Max profile visits per day
  like_limit: 50              # Max likes per day
  comment_limit: 20           # Max comments per day
  action_delay_seconds: 20    # Min delay between actions
```

### Automation Schedule (config.yaml)

```yaml
schedule:
  sessions:
    - name: morning
      time: "09:30"
      tasks: [post, like, comment, visit]
    - name: midday
      time: "12:30"
      tasks: [like, connect, comment, visit]
    - name: evening
      time: "15:30"
      tasks: [post, like, connect, comment, visit]

keywords:
  - "AI in Sales"
  - "Sales Automation"
  - "Revenue Operations"
  - "Go-to-Market Strategy"
```

---

## Safety & Compliance

### Built-in Safety Mechanisms

1. **Two-Layer Limits**:
   - Per-campaign daily caps (set per campaign)
   - Global daily limits (across all campaigns)
   - System enforces the minimum of both

2. **Action Delays**:
   - Configurable delay between actions (default: 20s)
   - Randomized to avoid bot detection
   - Respects LinkedIn rate limits

3. **Session Management**:
   - Persistent sessions prevent repeated logins
   - Automatic session refresh
   - Session expiration detection and reconnect

4. **Compliance Monitoring**:
   - Real-time activity logging
   - LLM analysis of message content
   - Automatic pause if warning signs detected
   - Manual review for high-risk actions

5. **Account Health Tracking**:
   - Monitors account restrictions
   - Detects engagement pattern anomalies
   - Recommends limit adjustments
   - Prevents account suspension

---

## Deployment

### Docker Deployment

```bash
# Build images
docker-compose build

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f backend
docker-compose logs -f automation

# Stop services
docker-compose down

# Cleanup (remove volumes)
docker-compose down -v
```

### Production Deployment with Nginx

1. **Configure Nginx** (`nginx/nginx.conf`):
   - SSL/TLS termination
   - WebSocket upgrade for browser gateway
   - Reverse proxy to backend and frontend

2. **Environment Setup**:
   - Set `ENV=production`
   - Use strong JWT secret
   - Enable HTTPS only
   - Configure CORS for your domain

3. **Database Backup**:
   ```bash
   docker exec linkedin_postgres pg_dump -U postgres linkedin_automation > backup.sql
   ```

4. **Health Checks**:
   ```bash
   curl http://localhost:8000/health
   curl http://localhost:3000/api/health
   ```

### Kubernetes Deployment (Optional)

Helm charts and Kubernetes manifests available in `k8s/` directory for enterprise deployments.

---

## API Documentation

### Authentication

All endpoints except `/register` and `/login` require JWT token:

```bash
Authorization: Bearer <your-jwt-token>
```

### Key Endpoints

#### User Management
```
POST   /register                 # Create account
POST   /login                    # Get JWT token
GET    /me                       # Current user profile
```

#### Campaigns
```
GET    /campaigns                # List all campaigns
POST   /campaigns                # Create campaign
GET    /campaigns/{id}           # Campaign details
PUT    /campaigns/{id}           # Update campaign
DELETE /campaigns/{id}           # Delete campaign
GET    /campaigns/{id}/progress  # Current progress vs limits
POST   /campaigns/{id}/start     # Start campaign
POST   /campaigns/{id}/pause     # Pause campaign
POST   /campaigns/{id}/resume    # Resume campaign
POST   /campaigns/{id}/stop      # Stop campaign
GET    /campaigns/{id}/recommendations  # AI recommendations
```

#### Leads
```
GET    /leads                    # List all leads
POST   /leads                    # Create lead
GET    /leads/{id}               # Lead details
PUT    /leads/{id}               # Update lead
DELETE /leads/{id}               # Delete lead
```

#### Analytics & Dashboards
```
GET    /dashboard/stats          # All-time KPIs
GET    /dashboard/analytics      # Time-ranged analytics with trends
GET    /dashboard/recommendations # AI-powered improvement suggestions
```

#### Activity Logging
```
GET    /logs                     # Get activity logs (paginated)
POST   /logs                     # Log action (internal)
GET    /logs/daily-count         # Daily action count for safety
```

#### Settings
```
GET    /settings                 # Get all global settings
POST   /settings                 # Update setting
```

#### Browser Gateway (Remote Login)
```
POST   /browser/start-login      # Initiate remote browser login
GET    /browser/check-session    # Verify LinkedIn session validity
WS     /ws/browser/{token}       # WebSocket for VNC streaming
```

### Full API Documentation

Visit `http://localhost:8000/docs` for interactive Swagger UI with all endpoints.

---

## Monitoring & Troubleshooting

### Logs

```bash
# Backend logs
docker logs linkedin_backend -f

# Automation agent logs
docker logs linkedin_automation -f

# PostgreSQL logs
docker logs linkedin_postgres -f

# Nginx logs (if deployed)
docker logs linkedin_nginx -f
```

### Common Issues

**Campaign stuck in "running" state:**
```bash
# Check Celery worker status
docker exec linkedin_backend celery -A app.celery_worker inspect active

# Restart worker if needed
docker restart linkedin_worker
```

**LinkedIn session expired:**
- Click "Check Session" on Accounts page
- If invalid, click "Reconnect LinkedIn"
- Use VNC browser window to complete login

**LLM not generating messages:**
- Verify Azure OpenAI credentials in `.env`
- Check API quota in Azure portal
- Review `/logs` endpoint for error messages

**Database connection errors:**
```bash
# Verify PostgreSQL is running
docker ps | grep postgres

# Check connection string in .env
echo $DATABASE_URL

# Test connection
docker exec linkedin_postgres psql -U postgres -d linkedin_automation -c "SELECT 1"
```

---

## Performance Optimization

### Database Optimization
- Indexed campaigns by status and created_at
- Indexed activity_logs by campaign_id and created_at
- Regular VACUUM and ANALYZE runs

### Caching
- Dashboard analytics cached for 5 minutes
- LLM responses cached for identical inputs
- Frontend uses SWR for intelligent data fetching

### Rate Limiting
- 100 requests/minute per IP for unauthenticated endpoints
- 1000 requests/minute per user for authenticated endpoints
- Automatic backoff for LinkedIn rate limits

---

## Architecture Decisions

### Why FastAPI?
- Async/await support for non-blocking I/O
- Automatic OpenAPI documentation
- Built-in dependency injection
- Superior performance (3-4x faster than Flask)

### Why Next.js?
- Server-side rendering for better SEO
- API routes for backend integration
- Image optimization built-in
- File-based routing simplicity

### Why Playwright?
- Supports multiple browsers (Chromium, Firefox, WebKit)
- Better element reliability than Selenium
- Built-in wait strategies
- Network interception capabilities

### Why PostgreSQL?
- Strong ACID guarantees
- Advanced data types (JSON, ARRAY)
- Excellent full-text search
- Proven reliability at scale

### Why Azure OpenAI?
- Enterprise security and compliance
- Region-specific deployments available
- Integration with Microsoft ecosystem
- Consistent API with OpenAI

---

## Contributing

We welcome contributions! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Guidelines
- Follow PEP 8 for Python code
- Use TypeScript for all frontend code
- Write tests for critical functionality
- Update documentation for new features
- Test locally with `docker-compose` before submitting PR

---

## Roadmap

### Q2 2026
- [ ] Multi-language support (Spanish, French, German)
- [ ] Advanced A/B testing with statistical significance
- [ ] LinkedIn group automation
- [ ] Email integration for lead nurturing

### Q3 2026
- [ ] WhatsApp Business integration
- [ ] Slack notifications for campaign events
- [ ] Advanced predictive analytics with ML
- [ ] Team collaboration features

### Q4 2026
- [ ] Native mobile app
- [ ] Calendar integration for scheduling
- [ ] CRM integrations (HubSpot, Salesforce)
- [ ] Custom webhooks for third-party tools

---

## FAQ

**Q: Is this compliant with LinkedIn's Terms of Service?**
A: We recommend reviewing LinkedIn's latest automation policies. The platform includes safety limits and compliance checks to reduce risk, but users are responsible for their account usage.

**Q: Can I use my existing LinkedIn credentials?**
A: Yes. You can either provide credentials in `.env` or use the browser login feature which is recommended for security.

**Q: How much does Azure OpenAI cost?**
A: Costs depend on API usage (per 1K tokens). For typical use cases with 50-100 leads, expect $5-20/month. Pricing available at azure.microsoft.com/openai.

**Q: Can I deploy to AWS/GCP instead of Docker?**
A: Yes. The application is containerized and can deploy to any cloud platform. See deployment documentation for cloud-specific guides.

**Q: How long does a campaign typically take?**
A: Lead generation campaigns usually run 4-8 weeks. Warmup campaigns are 2-4 weeks. This depends on your daily limits and target audience size.

---

## License

MIT License - see [LICENSE](LICENSE) file for details

---

## Support

- 📖 **Documentation**: [docs/](docs/)
- 🐛 **Issues**: [GitHub Issues](https://github.com/yourusername/linkedin-booster/issues)
- 💬 **Discussions**: [GitHub Discussions](https://github.com/yourusername/linkedin-booster/discussions)
- 📧 **Email**: support@example.com

---

## Acknowledgments

- Built with [FastAPI](https://fastapi.tiangolo.com/) and [Next.js](https://nextjs.org/)
- Browser automation by [Playwright](https://playwright.dev/)
- AI features powered by [Azure OpenAI](https://azure.microsoft.com/openai/)
- UI components from [shadcn/ui](https://ui.shadcn.com/)

---

<div align="center">

**Made with ❤️ by the LinkedIn Booster team**

[Star on GitHub](https://github.com/yourusername/linkedin-booster) • [Report Issues](https://github.com/yourusername/linkedin-booster/issues) • [Request Features](https://github.com/yourusername/linkedin-booster/discussions)

</div>
