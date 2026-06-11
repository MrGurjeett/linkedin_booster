"""
Comprehensive test for activity logging consistency.

Tests:
1. Direct DB logging (app/services/logger.py)
2. HTTP endpoint (POST /logs)
3. Account ID auto-resolution
4. Error handling and fail-safe behavior
5. Foreign key integrity

Run with:
    python tests/test_activity_logging.py
    
Or with pytest:
    pytest tests/test_activity_logging.py -v
"""

import pytest
from fastapi.testclient import FastAPI
from sqlalchemy.orm import Session
import json

from app.main import app
from app.database import SessionLocal, get_db
from app.models import Campaign, LinkedInAccount, ActivityLog, User
from app.services.logger import log_activity
from app.services.safe_logging import safe_log_activity


client = TestClient(app)


@pytest.fixture
def db_session():
    """Provide a test database session."""
    db = SessionLocal()
    yield db
    db.close()


@pytest.fixture
def test_user(db_session: Session):
    """Create a test user."""
    from app.auth import hash_password
    user = User(email="testuser@example.com", password=hash_password("testpass"))
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def test_account(db_session: Session, test_user: User):
    """Create a test LinkedIn account."""
    account = LinkedInAccount(
        user_id=test_user.id,
        email="linkedin@example.com",
        linkedin_email="linkedin@example.com",
        status="connected",
    )
    db_session.add(account)
    db_session.commit()
    return account


@pytest.fixture
def test_campaign(db_session: Session, test_user: User, test_account: LinkedInAccount):
    """Create a test campaign linked to an account."""
    campaign = Campaign(
        user_id=test_user.id,
        name="test_campaign",
        type="lead",
        message_template="Hi {name}",
        linkedin_account_id=test_account.id,  # CRITICAL: Must be linked
        connection_limit=10,
        message_limit=10,
    )
    db_session.add(campaign)
    db_session.commit()
    return campaign


class TestDirectLogging:
    """Test direct database logging via app/services/logger.py"""
    
    def test_log_activity_with_explicit_account(self, db_session: Session, test_campaign: Campaign, test_account: LinkedInAccount):
        """Test logging with explicit account_id."""
        log_activity(
            campaign_id=test_campaign.id,
            action="connection_sent",
            target="https://linkedin.com/in/person",
            status="success",
            account_id=test_account.id,
        )
        
        # Verify log was created
        log = db_session.query(ActivityLog).filter(
            ActivityLog.campaign_id == test_campaign.id
        ).first()
        
        assert log is not None
        assert log.account_id == test_account.id
        assert log.action == "connection_sent"
    
    def test_log_activity_auto_resolve_account(self, db_session: Session, test_campaign: Campaign, test_account: LinkedInAccount):
        """Test automatic account_id resolution from campaign."""
        log_activity(
            campaign_id=test_campaign.id,
            action="message_sent",
            target="target_person",
            status="success",
            # account_id=None (auto-resolve)
        )
        
        # Verify log was created with resolved account_id
        log = db_session.query(ActivityLog).filter(
            ActivityLog.campaign_id == test_campaign.id
        ).first()
        
        assert log is not None
        assert log.account_id == test_account.id  # Should be auto-resolved
        assert log.action == "message_sent"
    
    def test_log_activity_missing_campaign(self):
        """Test that logging with missing campaign raises error."""
        with pytest.raises(ValueError, match="not found"):
            log_activity(
                campaign_id=99999,  # Non-existent
                action="connection_sent",
                target="target",
            )
    
    def test_log_activity_campaign_no_account(self, db_session: Session, test_user: User):
        """Test that logging with campaign missing account raises error."""
        # Create campaign without linked account
        campaign = Campaign(
            user_id=test_user.id,
            name="no_account_campaign",
            type="lead",
            linkedin_account_id=None,  # NO ACCOUNT
        )
        db_session.add(campaign)
        db_session.commit()
        
        with pytest.raises(ValueError, match="no linked"):
            log_activity(
                campaign_id=campaign.id,
                action="connection_sent",
                target="target",
            )


class TestHTTPLogging:
    """Test HTTP endpoint logging (POST /logs)"""
    
    def test_post_logs_auto_resolve_account(self, db_session: Session, test_campaign: Campaign, test_account: LinkedInAccount):
        """Test that POST /logs auto-resolves account_id."""
        response = client.post(
            "/logs",
            json={
                "campaign_id": test_campaign.id,
                "action": "post_liked",
                "target": "post_123",
                "status": "success",
            },
            headers={"X-API-KEY": "test_key"},
        )
        
        assert response.status_code == 201
        
        # Verify log has account_id
        log = db_session.query(ActivityLog).filter(
            ActivityLog.campaign_id == test_campaign.id,
            ActivityLog.action == "post_liked"
        ).first()
        
        assert log is not None
        assert log.account_id == test_account.id  # Should be auto-resolved
    
    def test_post_logs_missing_campaign(self):
        """Test that POST /logs with missing campaign returns 400."""
        response = client.post(
            "/logs",
            json={
                "campaign_id": 99999,  # Non-existent
                "action": "connection_sent",
                "target": "target",
                "status": "success",
            },
            headers={"X-API-KEY": "test_key"},
        )
        
        assert response.status_code in [400, 422]  # Should fail
    
    def test_post_logs_campaign_no_account(self, db_session: Session, test_user: User):
        """Test that POST /logs fails if campaign has no account."""
        campaign = Campaign(
            user_id=test_user.id,
            name="no_account",
            type="lead",
            linkedin_account_id=None,
        )
        db_session.add(campaign)
        db_session.commit()
        
        response = client.post(
            "/logs",
            json={
                "campaign_id": campaign.id,
                "action": "connection_sent",
                "target": "target",
                "status": "success",
            },
            headers={"X-API-KEY": "test_key"},
        )
        
        assert response.status_code in [400, 422]


class TestSafeLogging:
    """Test fail-safe logging wrapper"""
    
    def test_safe_log_catches_errors(self, test_campaign: Campaign):
        """Test that safe_log_activity never raises."""
        # This should not raise even though campaign doesn't exist
        result = safe_log_activity(
            campaign_id=99999,
            action="test",
            target="test",
        )
        
        assert result is False  # Indicates failure
    
    def test_safe_log_succeeds(self, test_campaign: Campaign, test_account: LinkedInAccount):
        """Test that safe_log_activity succeeds for valid data."""
        result = safe_log_activity(
            campaign_id=test_campaign.id,
            action="connection_sent",
            target="target",
            account_id=test_account.id,
        )
        
        assert result is True  # Indicates success


class TestDataConsistency:
    """Test overall data consistency"""
    
    def test_no_null_account_id_in_logs(self, db_session: Session, test_campaign: Campaign):
        """Verify that no logs have NULL account_id."""
        # Create several logs
        for i in range(5):
            log_activity(
                campaign_id=test_campaign.id,
                action="connection_sent",
                target=f"target_{i}",
            )
        
        # Verify none have NULL account_id
        null_count = db_session.query(ActivityLog).filter(
            ActivityLog.account_id == None
        ).count()
        
        assert null_count == 0
    
    def test_all_logs_have_valid_campaign(self, db_session: Session):
        """Verify all logs reference valid campaigns."""
        invalid_count = db_session.query(ActivityLog).filter(
            ~ActivityLog.campaign_id.in_(
                db_session.query(Campaign.id)
            )
        ).count()
        
        assert invalid_count == 0
    
    def test_all_logs_have_valid_account(self, db_session: Session):
        """Verify all logs reference valid accounts."""
        from sqlalchemy import and_
        
        invalid_count = db_session.query(ActivityLog).filter(
            and_(
                ActivityLog.account_id != None,
                ~ActivityLog.account_id.in_(
                    db_session.query(LinkedInAccount.id)
                )
            )
        ).count()
        
        assert invalid_count == 0


if __name__ == "__main__":
    # Run with: python -m pytest tests/test_linkedin_login.py -v
    pytest.main([__file__, "-v"])
