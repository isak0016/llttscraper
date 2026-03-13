from contextlib import asynccontextmanager
from fastapi import FastAPI
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

playwright_instance = None
browser = None

@asynccontextmanager
async def lifespan(app):
    global playwright_instance, browser
    playwright_instance = await async_playwright().start()
    browser = await playwright_instance.chromium.launch(
        headless=True,
        executable_path="/usr/bin/chromium"
    )
    yield
    await browser.close()
    await playwright_instance.stop()

app = FastAPI(lifespan=lifespan)

async def block_resources(route):
    if route.request.resource_type in ["image", "media", "font", "stylesheet"]:
        await route.abort()
    else:
        await route.continue_()

@app.get("/scrape")
async def scrape(username: str):
    if not username:
        return {"error": "Please provide a username"}

    page = await browser.new_page()

    await page.route("**/*", block_resources)
    await page.goto(f"https://www.tiktok.com/@{username}")
    await page.wait_for_selector("[data-e2e='followers-count']", timeout=10000)

    soup = BeautifulSoup(await page.content(), "html.parser")
    stats = soup.find_all("strong", attrs={"data-e2e": lambda x: x and x.endswith("-count")})

    followers = None
    likes = None
    for stat in stats:
        if stat["data-e2e"] == "followers-count":
            followers = stat.text
        elif stat["data-e2e"] == "likes-count":
            likes = stat.text

    await page.close()

    if not followers and not likes:
        return {"error": f"Could not scrape @{username}"}

    return {"username": username, "followers": followers, "likes": likes}