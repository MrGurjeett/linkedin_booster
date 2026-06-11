import random

TRENDING_TOPICS = [
    "AI agents",
    "AI in software testing",
    "future of QA automation",
    "prompt engineering",
    "LLM applications in testing",
    "developer productivity with AI"
]

def get_trending_topic():
    return random.choice(TRENDING_TOPICS)