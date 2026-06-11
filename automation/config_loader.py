import yaml
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.yaml")

def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)

def get_daily_limits():
    config = load_config()
    return config.get("daily_limits", {
        "posts": 1, "likes": 15, "comments": 5,
        "connections": 10, "profile_visits": 10
    })

def get_per_session():
    config = load_config()
    return config.get("per_session", {
        "likes": 8, "comments": 3, "connections": 5, "profile_visits": 5
    })

def get_schedule():
    """Return the list of scheduled sessions from config."""
    config = load_config()
    return config.get("schedule", {}).get("sessions", [
        {"name": "morning",  "time": "09:30", "tasks": ["post"]},
        {"name": "midday",   "time": "12:30", "tasks": ["like", "comment"]},
        {"name": "evening",  "time": "18:00", "tasks": ["visit", "connect"]},
    ])

def get_delays():
    config = load_config()
    return config.get("delays", {"min_seconds": 45, "max_seconds": 150})

def get_keywords():
    config = load_config()
    return config.get("keywords", [])

def get_location():
    config = load_config()
    return config.get("location", "")
