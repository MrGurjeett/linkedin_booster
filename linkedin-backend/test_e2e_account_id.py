#!/usr/bin/env python3
"""
End-to-end test for account_id logging fix.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal, engine
from app.models import Campaign, LinkedInAccount, User
from app.services.logger import log_activity
from sqlalchemy import text

print("\n" + "=" * 70)
print("END-TO-END ACCOUNT_ID LOGGING TEST")
print("=" * 70)

try:
    # Test 1: Setup test data
    print("\n[SETUP] Creating test account and campaign...")
    db = SessionLocal()
    
    # Create a test user first (LinkedInAccount requires user_id)
    test_user = db.query(User).filter(User.email == 'e2e_test_user@example.com').first()
    if not test_user:
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        test_user = User(
            email='e2e_test_user@example.com',
            password=pwd_context.hash('password')
        )
        db.add(test_user)
        db.flush()
    user_id = test_user.id
    print(f"  ✓ Using test user: id={user_id}")
    
    test_account = LinkedInAccount(
        user_id=user_id,
        email='e2e_test_vid@example.com',
        status='connected'
    )
    db.add(test_account)
    db.flush()
    account_id = test_account.id
    print(f"  ✓ Created test account: id={account_id}")
    
    test_campaign = Campaign(
        name=f'e2e_test_campaign_{account_id}',
        type='lead',
        linkedin_account_id=account_id,
        connection_limit=10,
        message_limit=10,
        status='created'
    )
    db.add(test_campaign)
    db.flush()
    campaign_id = test_campaign.id
    db.commit()
    print(f"  ✓ Created test campaign: id={campaign_id}, account_id={account_id}")
    db.close()
    
    # Test 2: Log activity with account_id
    print("\n[LOG] Calling log_activity with account_id...")
    log_activity(
        campaign_id=campaign_id,
        account_id=account_id,
        action='e2e_test_action',
        target='https://linkedin.com/in/test-profile',
        status='success'
    )
    print(f"  ✓ Successfully logged activity")
    
    # Test 3: Verify the log was stored correctly
    print("\n[VERIFY] Checking database for logged entry...")
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT campaign_id, account_id, action, status
            FROM activity_logs
            WHERE campaign_id = :cid AND action = :act
            ORDER BY created_at DESC LIMIT 1
        """), {'cid': campaign_id, 'act': 'e2e_test_action'}).first()
        
        if not result:
            print("  ✗ No log entry found!")
            sys.exit(1)
        
        log_campaign_id, log_account_id, log_action, log_status = result
        
        print(f"  ✓ Log entry found:")
        print(f"    - campaign_id: {log_campaign_id} {'✓' if log_campaign_id == campaign_id else '✗'}")
        print(f"    - account_id: {log_account_id} {'✓' if log_account_id == account_id else '✗'}")
        print(f"    - action: {log_action} ✓")
        print(f"    - status: {log_status} ✓")
        
        if log_campaign_id == campaign_id and log_account_id == account_id:
            print("\n" + "=" * 70)
            print("✅ ALL TESTS PASSED - Account_id logging working correctly!")
            print("=" * 70)
            sys.exit(0)
        else:
            print("\n✗ Test failed - data mismatch")
            sys.exit(1)
            
except Exception as e:
    print(f"\n✗ Test failed with error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
