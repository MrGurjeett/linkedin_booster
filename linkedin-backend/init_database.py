#!/usr/bin/env python3
"""
Database initialization script for LinkedIn AI Growth Agent.

Creates all database tables and initializes schema if they don't exist.
Run this after deploying new migrations or in a fresh environment.

Usage:
    python init_database.py
"""

import sys
import logging
from sqlalchemy import inspect, text

# Setup path
sys.path.insert(0, "/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend")

from app.database import engine
from app import models

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


def check_table_exists(table_name: str) -> bool:
    """Check if a table exists in the database."""
    inspector = inspect(engine)
    return table_name in inspector.get_table_names()


def get_table_columns(table_name: str) -> set:
    """Get all column names for a table."""
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name)
    return {col['name'] for col in columns}


def init_database():
    """Initialize all database tables."""
    logger.info("🔄 Initializing database schema...")
    
    # Create all tables defined in models
    models.Base.metadata.create_all(bind=engine)
    
    logger.info("✅ Database schema created successfully")
    
    # Verify critical tables and columns
    logger.info("\n📋 Verifying schema...")
    
    # Check proxy_health table
    if check_table_exists("proxy_health"):
        logger.info("  ✅ proxy_health table exists")
        columns = get_table_columns("proxy_health")
        required_cols = {"proxy_id", "fail_count", "success_count", "consecutive_failures", 
                        "health_status", "last_failure", "last_used"}
        missing = required_cols - columns
        if missing:
            logger.warning(f"  ⚠️  Missing columns in proxy_health: {missing}")
        else:
            logger.info(f"  ✅ All required columns present")
    else:
        logger.warning("  ❌ proxy_health table missing!")
    
    # Check linkedin_accounts table enhancements
    if check_table_exists("linkedin_accounts"):
        logger.info("  ✅ linkedin_accounts table exists")
        columns = get_table_columns("linkedin_accounts")
        required_cols = {"safety_score", "connected_at"}
        missing = required_cols - columns
        if missing:
            logger.warning(f"  ⚠️  Missing columns in linkedin_accounts: {missing}")
        else:
            logger.info(f"  ✅ New columns present (safety_score, connected_at)")
    else:
        logger.warning("  ❌ linkedin_accounts table missing!")
    
    logger.info("\n✅ Database initialization complete!")
    return True


if __name__ == "__main__":
    try:
        init_database()
        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}", exc_info=True)
        sys.exit(1)
