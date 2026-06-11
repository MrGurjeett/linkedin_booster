import ast
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

errors = []

# 1. Syntax check
for fname in ["warmup_actions.py", "scheduler.py"]:
    with open(fname) as f:
        src = f.read()
    try:
        ast.parse(src)
        print(f"  {fname}: syntax OK")
    except SyntaxError as e:
        print(f"  {fname}: SYNTAX ERROR — {e}")
        errors.append(fname)

scheduler_src = open("scheduler.py").read()

# 2. Scheduler has new args
for token in ["--type", "--visit-limit", "--like-limit", "--comment-limit", "run_warmup", "visit_random_profile"]:
    if token not in scheduler_src:
        errors.append(f"scheduler.py missing: {token}")
        print(f"  FAIL: scheduler.py missing '{token}'")
    else:
        print(f"  scheduler.py has '{token}': OK")

# 3. warmup_actions exports
sys.path.insert(0, ".")
from warmup_actions import visit_random_profile, like_post, comment_post, random_delay
import inspect
for fn in [visit_random_profile, like_post, comment_post]:
    params = inspect.signature(fn).parameters
    if "page" not in params:
        errors.append(f"{fn.__name__} missing page param")
        print(f"  FAIL: {fn.__name__} missing 'page' parameter")
    else:
        print(f"  {fn.__name__}(page, ...): OK")

print()
if errors:
    print(f"=== {len(errors)} error(s): {errors} ===")
    sys.exit(1)
else:
    print("=== All warmup integration checks PASSED ===")
