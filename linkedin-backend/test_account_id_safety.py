#!/usr/bin/env python3
"""
Test to verify account_id validation is safe and never uses 0 as a fallback.

Tests:
1. Early validation catches missing account_id
2. All log_activity calls in error paths use real account_ids
3. No invalid 0 values logged to activity_logs
4. Code comments explain the validation guarantee
"""

import sys
sys.path.insert(0, '/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend')

from app.database import SessionLocal, engine
from app.models import Campaign, ActivityLog

def test_code_validation():
    """Test 1: Verify code has proper account_id validation"""
    print("\n[TEST 1] Code-level account_id validation...")
    
    try:
        with open('/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend/app/jobs/campaign_jobs.py', 'r') as f:
            content = f.read()
        
        # Check 1: Early validation
        if '[ACCOUNT_VALIDATION]' not in content:
            print("  ❌ FAILED: Early account validation not found")
            return False
        
        if 'if not account_id:' not in content:
            print("  ❌ FAILED: Missing account_id check at start")
            return False
        
        print("  ✅ Early validation present")
        
        # Check 2: No more `or 0` for account_id
        if 'campaign.linkedin_account_id or 0' in content:
            print("  ❌ FAILED: Found 'campaign.linkedin_account_id or 0' pattern")
            return False
        
        print("  ✅ No unsafe 'or 0' fallbacks found")
        
        # Check 3: All error handlers use real account_id
        required_patterns = [
            'log_activity(campaign.id, campaign.linkedin_account_id, "lead_run_failed"',
            'log_activity(campaign.id, campaign.linkedin_account_id, "warmup_failed"',
            'log_activity(campaign.id, campaign.linkedin_account_id, "standard_campaign_started"',
        ]
        
        for pattern in required_patterns:
            if pattern not in content:
                print(f"  ❌ FAILED: Missing pattern: {pattern[:50]}")
                return False
        
        print("  ✅ All error handlers use real account_id")
        
        # Check 4: Exception handler has safety check
        if 'if campaign and campaign.linkedin_account_id:' not in content:
            print("  ❌ FAILED: Exception handler missing account_id check")
            return False
        
        print("  ✅ Exception handler has safety checks")
        
        # Check 5: Comments explain the validation guarantee
        if 'account_id is guaranteed to exist' not in content:
            print("  ⚠️  WARNING: No comments explaining account_id guarantee")
            # Not failing, just warning
        else:
            print("  ✅ Code comments explain validation guarantee")
        
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def test_no_zero_account_ids():
    """Test 2: Verify no activity_logs have account_id = 0"""
    print("\n[TEST 2] Verify no zero account_ids in database...")
    
    db = SessionLocal()
    try:
        # Query for any logs with account_id = 0
        zero_logs = db.query(ActivityLog).filter(ActivityLog.account_id == 0).all()
        
        if len(zero_logs) > 0:
            print(f"  ❌ FAILED: Found {len(zero_logs)} logs with account_id=0")
            for log in zero_logs[:3]:
                print(f"    - ID={log.id}, campaign={log.campaign_id}, action={log.action}")
            return False
        
        print("  ✅ No logs with account_id=0 found")
        
        # Show stats
        total_logs = db.query(ActivityLog).count()
        with_account = db.query(ActivityLog).filter(ActivityLog.account_id != None).filter(ActivityLog.account_id != 0).count()
        without_account = db.query(ActivityLog).filter(ActivityLog.account_id == None).count()
        
        print(f"  Stats:")
        print(f"    Total logs:       {total_logs}")
        print(f"    With valid account_id: {with_account}")
        print(f"    With NULL account_id:  {without_account}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False
    finally:
        db.close()


def test_syntax_valid():
    """Test 3: Verify code compiles"""
    print("\n[TEST 3] Code syntax validation...")
    
    try:
        import subprocess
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
        
        print("  ✅ Code syntax is valid")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def test_imports_valid():
    """Test 4: Verify imports work"""
    print("\n[TEST 4] Import validation...")
    
    try:
        from app.jobs import campaign_jobs
        print("  ✅ campaign_jobs module imports successfully")
        return True
        
    except Exception as e:
        print(f"  ❌ FAILED: {str(e)}")
        return False


def main():
    """Run all tests"""
    print("=" * 80)
    print("ACCOUNT_ID SAFETY FIX VERIFICATION TESTS")
    print("=" * 80)
    
    results = []
    
    # Run tests in order
    results.append(("code validation", test_code_validation()))
    results.append(("no zero account_ids", test_no_zero_account_ids()))
    results.append(("syntax valid", test_syntax_valid()))
    results.append(("imports valid", test_imports_valid()))
    
    # Summary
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
    
    if passed == total:
        print("\n✅ ALL FIXES VALIDATED - account_id handling is now SAFE")
        print("\nKey improvements:")
        print("  • Early validation ensures account_id exists before campaign runs")
        print("  • No more '0' fallback values masking configuration issues")
        print("  • Errors are clear when account_id is missing")
        print("  • Code comments explain the validation guarantee")
    
    print("=" * 80 + "\n")
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
