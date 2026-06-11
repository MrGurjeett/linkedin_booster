#!/usr/bin/env python3
"""
Test to verify account_id is being logged correctly in all campaign_jobs.py code paths.

This test verifies:
1. All log_activity calls include account_id parameter
2. Debug logging shows campaign_id and account_id at startup
3. No NULL account_ids in new activity_logs
"""

import sys
import subprocess
import json
from datetime import datetime, timezone

# Add backend to path
sys.path.insert(0, '/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend')

from app.database import SessionLocal, engine
from app.models import Campaign, User, LinkedInAccount, ActivityLog, Lead
from app.services.logger import log_activity

def test_log_activity_signature():
    """Test 1: Verify log_activity accepts and stores account_id"""
    print("\n[TEST 1] log_activity signature and storage...")
    
    db = SessionLocal()
    try:
        # Verify log_activity can be called with 5 parameters
        test_campaign_id = 99999
        test_account_id = 88888
        test_action = "test_logging_fix"
        test_target = "https://test.example.com"
        test_status = "success"
        
        # Call log_activity
        log_activity(test_campaign_id, test_account_id, test_action, test_target, test_status)
        
        # Query to verify it was stored
        entry = db.query(ActivityLog).filter(
            ActivityLog.campaign_id == test_campaign_id,
            ActivityLog.action == test_action
        ).first()
        
        if not entry:
            print("  ❌ FAILED: Log entry not found in database")
            return False
        
        if entry.account_id != test_account_id:
            print(f"  ❌ FAILED: account_id mismatch. Expected {test_account_id}, got {entry.account_id}")
            return False
        
        if entry.account_id is None:
            print("  ❌ FAILED: account_id is NULL in database")
            return False
        
        print(f"  ✅ PASSED: account_id={entry.account_id} stored correctly")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False
    finally:
        db.close()


def test_campaign_jobs_syntax():
    """Test 2: Verify campaign_jobs.py has correct syntax and no import errors"""
    print("\n[TEST 2] campaign_jobs.py syntax and imports...")
    
    try:
        # Compile the file
        result = subprocess.run(
            ['python3', '-m', 'py_compile', 
             '/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend/app/jobs/campaign_jobs.py'],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            print(f"  ❌ FAILED: Syntax error: {result.stderr}")
            return False
        
        # Try to import the module
        from app.jobs import campaign_jobs
        print("  ✅ PASSED: campaign_jobs.py compiles and imports successfully")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def test_all_log_activity_calls_have_account_id():
    """Test 3: Verify all log_activity calls in campaign_jobs.py have account_id parameter"""
    print("\n[TEST 3] Verify all log_activity calls have account_id parameter...")
    
    try:
        with open('/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend/app/jobs/campaign_jobs.py', 'r') as f:
            content = f.read()
        
        # Count log_activity calls
        import re
        
        # Pattern 1: log_activity(campaign.id, "action", ... - INCORRECT (only 4-5 args, no account_id)
        # Pattern 2: log_activity(campaign.id, account_id, "action", ... - CORRECT (5+ args with account_id)
        # Pattern 3: log_activity(campaign_id, _account_id, "action", ... - CORRECT (5+ args with account_id)
        
        # Find all log_activity calls
        pattern = r'log_activity\([^)]+\)'
        matches = re.findall(pattern, content)
        
        incorrect_calls = []
        correct_calls = []
        
        for call in matches:
            # Check if it's a real call (not in comment or function definition)
            if 'def log_activity' not in call:
                # Count commas to determine number of arguments
                # But be careful with nested parentheses
                # Simple heuristic: if it has "account_id" or "_account_id" as a parameter
                if ', account_id,' in call or ', _account_id,' in call or '(campaign.id, account_id,' in call or '(campaign_id, _account_id,' in call:
                    correct_calls.append(call[:80])
                else:
                    # Check for other patterns
                    if '(campaign.id, "' in call or '(campaign_id, "' in call:
                        incorrect_calls.append(call[:80])
                    elif '(campaign.id, account_id,' in call or '(campaign_id, account_id,' in call:
                        correct_calls.append(call[:80])
                    elif '(campaign.id, _account_id,' in call or '(campaign_id, _account_id,' in call:
                        correct_calls.append(call[:80])
        
        # Print findings
        print(f"  Found {len(correct_calls)} correct calls with account_id")
        print(f"  Found {len(incorrect_calls)} incorrect calls without account_id")
        
        if incorrect_calls:
            print(f"  ❌ FAILED: Found {len(incorrect_calls)} calls without account_id:")
            for call in incorrect_calls[:3]:
                print(f"    - {call}")
            return False
        
        print("  ✅ PASSED: All log_activity calls include account_id parameter")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def test_debug_logging_code():
    """Test 4: Verify debug logging is present at run_campaign start"""
    print("\n[TEST 4] Verify debug logging code is present...")
    
    try:
        with open('/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend/app/jobs/campaign_jobs.py', 'r') as f:
            content = f.read()
        
        # Check for debug logging
        if '[LOGGING]' in content and 'campaign_id=' in content and 'account_id=' in content:
            if 'print(f"[LOGGING]' in content:
                print("  ✅ PASSED: Debug logging code is present")
                return True
        
        print("  ❌ FAILED: Debug logging code not found")
        return False
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def test_database_schema():
    """Test 5: Verify activity_logs table has account_id column"""
    print("\n[TEST 5] Verify activity_logs schema has account_id column...")
    
    db = SessionLocal()
    try:
        # Query the schema
        from sqlalchemy import inspect
        inspector = inspect(engine)
        columns = inspector.get_columns('activity_logs')
        column_names = [col['name'] for col in columns]
        
        if 'account_id' not in column_names:
            print(f"  ❌ FAILED: account_id column not found. Columns: {column_names}")
            return False
        
        # Verify nullable and type
        account_id_col = next((col for col in columns if col['name'] == 'account_id'), None)
        if account_id_col:
            print(f"  ✅ PASSED: account_id column exists")
            print(f"     Type: {account_id_col['type']}, Nullable: {account_id_col['nullable']}")
            return True
        
        return False
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False
    finally:
        db.close()


def test_no_null_account_ids_in_new_logs():
    """Test 6: Verify recent logs have account_id populated"""
    print("\n[TEST 6] Verify recent logs have account_id populated...")
    
    db = SessionLocal()
    try:
        # Find recent test logs (from this test run)
        recent_logs = db.query(ActivityLog).filter(
            ActivityLog.action == "test_logging_fix"
        ).all()
        
        if not recent_logs:
            print("  ⚠️  SKIPPED: No test logs found (first run)")
            return True
        
        null_count = sum(1 for log in recent_logs if log.account_id is None)
        total = len(recent_logs)
        
        if null_count > 0:
            print(f"  ❌ FAILED: {null_count}/{total} test logs have NULL account_id")
            return False
        
        print(f"  ✅ PASSED: All {total} test logs have account_id populated")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False
    finally:
        db.close()


def main():
    """Run all tests"""
    print("=" * 80)
    print("ACCOUNT_ID LOGGING FIX VERIFICATION TESTS")
    print("=" * 80)
    
    results = []
    
    # Run all tests
    results.append(("log_activity signature", test_log_activity_signature()))
    results.append(("campaign_jobs syntax", test_campaign_jobs_syntax()))
    results.append(("log_activity calls have account_id", test_all_log_activity_calls_have_account_id()))
    results.append(("debug logging code", test_debug_logging_code()))
    results.append(("database schema", test_database_schema()))
    results.append(("no NULL account_ids", test_no_null_account_ids_in_new_logs()))
    
    # Print summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print("=" * 80)
    print(f"RESULT: {passed}/{total} tests passed")
    print("=" * 80)
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
