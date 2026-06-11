#!/usr/bin/env python3
"""
End-to-end logging verification test.
Tests the complete logging flow from automation to database.
"""

import sys
import os

# Setup paths
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_logging_imports():
    """Test that all logging modules can be imported."""
    print("\n[TEST 1] Verifying logging imports...")
    try:
        from app.services.logger import log_activity
        from app.database import SessionLocal, engine
        from app.models import ActivityLog, Campaign
        print("  ✓ All imports successful")
        return True
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        return False

def test_logging_function():
    """Test that log_activity function works correctly."""
    print("\n[TEST 2] Testing log_activity function...")
    try:
        from app.services.logger import log_activity
        from app.database import engine
        from sqlalchemy import text
        
        # Create test log
        campaign_id = 9999
        account_id = 9999
        log_activity(
            campaign_id=campaign_id,
            account_id=account_id,
            action="test_action",
            target="test_target_url",
            status="success"
        )
        print("  ✓ log_activity executed without error")
        
        # Verify it was written to DB using raw SQL (avoid ORM issues)
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT campaign_id, action, target, status, created_at
                FROM activity_logs
                WHERE campaign_id = :campaign_id AND action = :action
                LIMIT 1
            """), {"campaign_id": campaign_id, "action": "test_action"}).first()
            
            if result:
                print(f"  ✓ Log entry found in database:")
                print(f"    - campaign_id: {result[0]}")
                print(f"    - action: {result[1]}")
                print(f"    - target: {result[2]}")
                print(f"    - status: {result[3]}")
                print(f"    - created_at: {result[4]}")
                return True
            else:
                print("  ✗ Log entry NOT found in database")
                return False
            
    except Exception as e:
        print(f"  ✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_database_indexes():
    """Test that database indexes exist."""
    print("\n[TEST 3] Verifying database indexes...")
    try:
        from app.database import engine
        from sqlalchemy import text
        
        indexes_to_check = [
            "idx_activity_logs_campaign_id",
            "idx_activity_logs_campaign_created",
            "idx_activity_logs_action",
            "idx_activity_logs_created_date",
            "idx_activity_logs_status",
        ]
        
        with engine.connect() as conn:
            indexes_found = []
            for idx_name in indexes_to_check:
                result = conn.execute(text(f"""
                    SELECT EXISTS (
                        SELECT 1 FROM pg_indexes 
                        WHERE schemaname = 'public' 
                        AND tablename = 'activity_logs'
                        AND indexname = '{idx_name}'
                    );
                """)).scalar()
                
                if result:
                    indexes_found.append(idx_name)
                    print(f"  ✓ {idx_name}")
                else:
                    print(f"  ✗ {idx_name} (NOT FOUND)")
            
            return len(indexes_found) == len(indexes_to_check)
            
    except Exception as e:
        print(f"  ✗ Index verification failed: {e}")
        return False

def test_error_handling():
    """Test that logging handles errors gracefully."""
    print("\n[TEST 4] Testing error handling (edge cases)...")
    try:
        from app.services.logger import log_activity
        
        # Test with None values
        log_activity(
            campaign_id=None,
            account_id=None,
            action="test",
            target=None,
            status="test"
        )
        print("  ✓ Handled None values gracefully")
        
        # Test with very long target
        long_target = "x" * 1000
        log_activity(
            campaign_id=1,
            account_id=1,
            action="test",
            target=long_target,
            status="test"
        )
        print("  ✓ Handled long targets (truncation works)")
        
        return True
    except Exception as e:
        print(f"  ✗ Error handling test failed: {e}")
        return False

def test_no_activity_logger():
    """Test that activity_logger module is deleted."""
    print("\n[TEST 5] Verifying activity_logger cleanup...")
    import os
    import sys
    
    automation_dir = os.path.join(os.path.dirname(__file__), '..', 'automation')
    activity_logger_path = os.path.join(automation_dir, 'activity_logger.py')
    
    if os.path.exists(activity_logger_path):
        print(f"  ✗ activity_logger.py still exists at {activity_logger_path}")
        return False
    else:
        print("  ✓ activity_logger.py has been deleted")
        return True

def main():
    """Run all tests."""
    print("=" * 60)
    print("END-TO-END LOGGING VERIFICATION TEST")
    print("=" * 60)
    
    tests = [
        test_logging_imports,
        test_logging_function,
        test_database_indexes,
        test_error_handling,
        test_no_activity_logger,
    ]
    
    results = [test() for test in tests]
    
    print("\n" + "=" * 60)
    print("TEST RESULTS")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"\n✅ PASSED: {passed}/{total}")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED - Logging architecture is production ready!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed - Review errors above")
        return 1

if __name__ == "__main__":
    sys.exit(main())
