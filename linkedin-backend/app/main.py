import os

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from app.auth import router as auth_router
from app.campaigns import router as campaign_router
from app.leads import router as leads_router
from app.accounts import router as accounts_router
from app.settings import router as settings_router
from app.logs import router as logs_router
from app.dashboard import router as dashboard_router
from app.browser import router as browser_router
from app.api.profile import router as profile_router
from app.api.linkedin import router as linkedin_router
from app.api.admin import router as admin_router
from app.api.proxies import router as proxies_router
from app.database import engine
from app import models
from app.jobs.daily_jobs import register_scheduled_jobs
from app.startup_validation import validate_startup

models.Base.metadata.create_all(bind=engine)

# Validate data consistency on startup
try:
    validate_startup()
except Exception as e:
    print(f"⚠️  Warning: Data validation failed: {e}")

# Register scheduled jobs (daily recovery tasks)
try:
    register_scheduled_jobs()
except Exception as e:
    print(f"⚠️  Warning: Could not register scheduled jobs: {e}")

ENV = os.getenv("ENV", "development")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
BUILD_ID = os.getenv("BUILD_ID", "dev")

# Disable interactive docs in production to avoid exposing the API surface
_docs_kwargs = (
    {"docs_url": None, "redoc_url": None, "openapi_url": None}
    if ENV == "production"
    else {}
)

app = FastAPI(root_path="/api", **_docs_kwargs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://168.144.23.144",
        "http://168.144.23.144:3000",
        "https://boostlinkedin.app",
        "https://www.boostlinkedin.app",
        "http://boostlinkedin.app",
        "http://www.boostlinkedin.app",
        "https://boostlink.live",
        "https://www.boostlink.live",
        "http://boostlink.live",
        "http://www.boostlink.live",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(auth_router)
app.include_router(campaign_router)
app.include_router(leads_router)
app.include_router(accounts_router)
app.include_router(settings_router)
app.include_router(logs_router)
app.include_router(dashboard_router)
app.include_router(browser_router)
app.include_router(profile_router)
app.include_router(linkedin_router)
app.include_router(admin_router, prefix="/admin")
app.include_router(proxies_router)


@app.get("/")
def home():
    return {"message": "LinkedIn AI Backend Running"}


@app.get("/version")
def version():
    return {
        "version": APP_VERSION,
        "build": BUILD_ID,
    }


@app.get("/health")
def health():
    return {"status": "ok"}