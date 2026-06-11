import asyncio
from playwright.async_api import async_playwright

SESSION_FILE = "test_storage_state.json"

async def test_linkedin_login():

    async with async_playwright() as p:

        browser = await p.chromium.launch(
            headless=False,
            args=["--start-maximized"]
        )

        context = await browser.new_context()
        page = await context.new_page()

        print("Opening LinkedIn login...")

        await page.goto("https://www.linkedin.com/login")

        print("Please login manually...")

        page.on("framenavigated", lambda frame: print("Navigated:", frame.url))

        print("Waiting for LinkedIn authentication...")

        for i in range(300):

            cookies = await context.cookies()

            # safer check
            linkedin_cookie = next(
                (
                    c for c in cookies
                    if c["name"] == "li_at" and "linkedin.com" in c["domain"]
                ),
                None
            )

            if linkedin_cookie:

                print("Login detected!")
                print("li_at cookie found:", linkedin_cookie["domain"])

                print("Saving session...")

                await context.storage_state(path=SESSION_FILE)

                print("Session saved successfully:", SESSION_FILE)

                break

            await asyncio.sleep(1)

        else:
            raise Exception("LinkedIn login not completed within timeout")

        await browser.close()


asyncio.run(test_linkedin_login())