#!/usr/bin/env python3
"""
Comprehensive test suite for logging refactoring.

Validates:
1. safe_log is at module level with campaign parameter
2. No direct log_activity calls outside safe_log
3. Function signatures updated correctly
4. safe_log handles missing account_id gracefully
5. Syntax is valid
"""

import subprocess
import sys
import re

def test_module_level_safe_log():
    """Verify safe_log is defined at module level."""
    print("[TEST 1] Module-level safe_log definition...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        content = f.read()
    
    # Check for module-level safe_log definition
    pattern = r"^def safe_log\(campaign, action.*?\):"
    if re.search(pattern, content, re.MULTILINE):
        print("  ✅ safe_log defined at module level with campaign parameter")
        return True
    else:
        print("  ❌ safe_log NOT found at module level")
        return False


def test_safe_log_imports_log_activity():
    """Verify log_activity is imported inside safe_log, not at run_campaign."""
    print("[TEST 2] log_activity import location...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        lines = f.readlines()
    
    # Find safe_log function
    safe_log_start = None
    for i, line in enumerate(lines):
        if re.match(r"^def safe_log\(campaign", line):
            safe_log_start = i
            break
    
    if not safe_log_start:
        print("  ❌ safe_log not found")
        return False
    
    # Find safe_log end (next function definition)
    safe_log_end = len(lines)
    for i in range(safe_log_start + 1, len(lines)):
        if re.match(r"^def ", lines[i]) and not lines[i].strip().startswith("#"):
            safe_log_end = i
            break
    
    # Check for log_activity import in safe_log
    safe_log_code = "".join(lines[safe_log_start:safe_log_end])
    if "from app.services.logger import log_activity" in safe_log_code:
        print("  ✅ log_activity imported inside safe_log")
        return True
    else:
        print("  ❌ log_activity NOT imported inside safe_log")
        return False


def test_no_direct_log_activity_calls():
    """Verify no direct log_activity calls outside safe_log."""
    print("[TEST 3] No direct log_activity calls outside safe_log...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        lines = f.readlines()
    
    # Find safe_log function
    safe_log_start = None
    safe_log_end = len(lines)
    for i, line in enumerate(lines):
        if re.match(r"^def safe_log\(campaign", line):
            safe_log_start = i
    
    for i in range(safe_log_start + 1, len(lines)) if safe_log_start else range(len(lines)):
        if re.match(r"^def ", lines[i]) and not lines[i].strip().startswith("#"):
            safe_log_end = i
            break
    
    # Check for direct log_activity calls outside safe_log
    if safe_log_start:
        code_before = "".join(lines[:safe_log_start])
        code_after = "".join(lines[safe_log_end:])
        code_outside = code_before + code_after
    else:
        code_outside = "".join(lines)
    
    # Count direct log_activity calls (not in safe_log)
    matches = re.findall(r"log_activity\(", code_outside)
    
    if len(matches) == 0:
        print("  ✅ No direct log_activity calls found outside safe_log")
        return True
    else:
        print(f"  ❌ Found {len(matches)} direct log_activity calls outside safe_log")
        return False


def test_function_signatures():
    """Verify campaign runner function signatures no longer have log_activity parameter."""
    print("[TEST 4] Function signatures updated...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        content = f.read()
    
    # Check function signatures
    functions_to_check = [
        r"def _run_lead_campaign\(db, campaign, runtime_env=None, effective_limits=None\):",
        r"def _run_warmup_campaign\(db, campaign, runtime_env=None, effective_limits=None\):",
        r"def _run_standard_campaign\(db, campaign, runtime_env=None\):",
    ]
    
    all_correct = True
    for pattern in functions_to_check:
        if re.search(pattern, content):
            func_name = pattern.split("(")[0].replace("def ", "")
            print(f"  ✅ {func_name} signature correct")
        else:
            func_name = pattern.split("(")[0].replace("def ", "")
            print(f"  ❌ {func_name} signature incorrect")
            all_correct = False
    
    return all_correct


def test_safe_log_called():
    """Verify safe_log is being called in campaign runners."""
    print("[TEST 5] safe_log is called in campaign runners...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        content = f.read()
    
    # Count safe_log calls
    safe_log_calls = re.findall(r"safe_log\(campaign,", content)
    
    if len(safe_log_calls) > 0:
        print(f"  ✅ Found {len(safe_log_calls)} calls to safe_log(campaign, ...)")
        return True
    else:
        print("  ❌ No calls to safe_log found")
        return False


def test_safe_log_handles_missing_account_id():
    """Verify safe_log has visibility message for missing account_id."""
    print("[TEST 6] safe_log handles missing account_id...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        content = f.read()
    
    # Check for [LOGGING SKIPPED] message (required format)
    if "[LOGGING SKIPPED]" in content and "campaign_id=" in content and "action=" in content:
        print("  ✅ safe_log has visibility message for missing account_id")
        return True
    else:
        print("  ❌ Missing visibility message for account_id")
        return False


def test_syntax_valid():
    """Verify code has valid Python syntax."""
    print("[TEST 7] Syntax validation...")
    
    result = subprocess.run(
        ["python3", "-m", "py_compile", "app/jobs/campaign_jobs.py"],
        capture_output=True,
        text=True,
    )
    
    if result.returncode == 0:
        print("  ✅ Code syntax is valid")
        return True
    else:
        print(f"  ❌ Syntax error: {result.stderr}")
        return False


def test_import_valid():
    """Verify module can be imported without errors."""
    print("[TEST 8] Import validation...")
    
    try:
        from app.jobs import campaign_jobs
        print("  ✅ campaign_jobs module imports successfully")
        return True
    except Exception as e:
        print(f"  ❌ Import failed: {str(e)}")
        return False


def test_safe_log_signature():
    """Verify safe_log has correct signature."""
    print("[TEST 9] safe_log signature validation...")
    
    import ast
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        tree = ast.parse(f.read())
    
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "safe_log":
            # Check arguments
            args = [arg.arg for arg in node.args.args]
            if args == ["campaign", "action", "target", "status"]:
                print("  ✅ safe_log signature is correct: (campaign, action, target, status)")
                return True
            else:
                print(f"  ❌ Incorrect signature: {args}")
                return False
    
    print("  ❌ safe_log not found")
    return False


def test_no_local_safe_log_in_run_campaign():
    """Verify run_campaign doesn't define local safe_log."""
    print("[TEST 10] No local safe_log in run_campaign...")
    
    with open("app/jobs/campaign_jobs.py", "r") as f:
        lines = f.readlines()
    
    in_run_campaign = False
    found_local_safe_log = False
    
    for i, line in enumerate(lines):
        if "def run_campaign(campaign_id: int):" in line:
            in_run_campaign = True
        
        if in_run_campaign and "def " in line and "safe_log" in line and i > 0 and "def run_campaign" not in lines[i-1]:
            found_local_safe_log = True
            break
    
    if not found_local_safe_log:
        print("  ✅ No local safe_log definition in run_campaign")
        return True
    else:
        print("  ❌ Found local safe_log in run_campaign")
        return False


# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 80)
    print("LOGGING REFACTORING TEST SUITE")
    print("=" * 80)
    print()
    
    results = []
    results.append(("Module-level safe_log", test_module_level_safe_log()))
    results.append(("log_activity import in safe_log", test_safe_log_imports_log_activity()))
    results.append(("No direct log_activity calls", test_no_direct_log_activity_calls()))
    results.append(("Function signatures updated", test_function_signatures()))
    results.append(("safe_log is called", test_safe_log_called()))
    results.append(("safe_log handles missing account_id", test_safe_log_handles_missing_account_id()))
    results.append(("Syntax is valid", test_syntax_valid()))
    results.append(("Module imports", test_import_valid()))
    results.append(("safe_log signature correct", test_safe_log_signature()))
    results.append(("No local safe_log in run_campaign", test_no_local_safe_log_in_run_campaign()))
    
    print()
    print("=" * 80)
    print("TEST RESULTS")
    print("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print()
    print(f"TOTAL: {passed}/{total} tests passed")
    print()
    
    if passed == total:
        print("✅ ALL LOGGING REFACTORING TESTS PASSED")
        sys.exit(0)
    else:
        print(f"❌ {total - passed} TESTS FAILED")
        sys.exit(1)
