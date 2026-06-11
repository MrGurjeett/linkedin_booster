#!/usr/bin/env python3
"""
Simplified end-to-end test for account_id logging fix.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.logger import log_activity
from app.database import engine
from sqlalchemy import text

print("\n" + "=" * 70)
print("SIMPLIFIED E2E TEST - ACCOUNT_ID LOGGING")
print("=" * 70)

try:
    # Test parameters
    test_campaign_id = 12345
    test_account_id = 54321
    test_action = "e2e_simple_test"
    test_target = "https://linkedin.com/in/test"
    
    print("\n[TEST] Calling log_activity with account_id...")
    log_activity(
        campaign_id=test_campaign_id,
        account_id=test_account_id,
        action=test_action,
        target=test_target,
        status="success"
    )
    print(f"  ✓ log_activity() executed")
    
    print("\n[VERIFY] Checking database for logged entry...")
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT campaign_id, account_id, action, target, status
            FROM activity_logs
            WHERE campaign_id = :cid AND action = :act
            ORDER BY created_at DESC LIMIT 1
        """), {'cid': test_campaign_id, 'act': test_action}).first()
        
        if not result:
            print("  ✗ No log entry found!")
            sys.exit(1)
        
        log_cid, log_aid, log_action, log_target, log_status = result
        
        print(f"  ✓ Log entry found:")
        print(f"    - campaign_id: {log_cid} {'✓' if log_cid == test_campaign_id else '✗'}")
        print(f"    - account_id: {log_aid} {'✓' if log_aid == test_account_id else '✗'}")
        print(f"    - action: {log_action}")
        print(f"    - target: {log_target}")
        print(f"    - status: {log_status}")
        
        if log_cid == test_campaign_id and log_aid == test_account_id:
            print("\n" + "=" * 70)
            print("✅ TEST PASSED - Account_id is properly stored!")
            print("=" * 70)
            sys.exit(0)
        else:
            print("\n✗ Test failed - data mismatch")
            sys.exit(1)
            
except Exception as e:
    print(f"\n✗ Test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
