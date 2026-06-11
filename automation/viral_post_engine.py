import os
from dotenv import load_dotenv
from openai import AzureOpenAI
from trend_detector import get_trending_topic

load_dotenv(override=True)

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("OPENAI_API_VERSION", "2025-01-01-preview"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
)

def generate_viral_post():

    topic = get_trending_topic()

    prompt = f"""
Write a high engagement LinkedIn post.

Topic: {topic}

Structure:
- Strong hook
- Short insight
- 3-5 bullet points
- End with a question

Tone: authentic and professional.
"""

    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1"),
        messages=[
            {"role": "system", "content": "You are an expert LinkedIn ghostwriter."},
            {"role": "user", "content": prompt}
        ]
    )

    return response.choices[0].message.content