from viral_post_engine import generate_viral_post
from database import log_post
from browser import start_browser, publish_post

def create_post(page=None):
    try:
        post = generate_viral_post()

        print("\nSuggested LinkedIn Post:\n")
        print(post)

        log_post(post)

        if page:
            publish_post(page, post)

        return post
    except Exception as e:
        print(f"Error generating post: {e}")
        return None

if __name__ == "__main__":
    browser, page = start_browser()
    create_post(page)