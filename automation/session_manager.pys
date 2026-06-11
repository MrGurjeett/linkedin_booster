import os

SESSION_FILE = "linkedin_session.json"

def refresh_cookies(context):
    """
    Save the latest cookies and session storage
    from the browser context.
    """
    try:
        context.storage_state(path=SESSION_FILE)
        print("Session cookies refreshed successfully.")
    except Exception as e:
        print(f"Failed to refresh cookies: {e}")
