import asyncio
from playwright.async_api import async_playwright

running_tasks = {}

async def gc_rename_loop(
    task_id: str,
    thread_id: str,
    names: list,
    delay: int,
    session_state="sessions/ig_web.json"
):
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )

        context = await browser.new_context(
            storage_state=session_state,
            viewport={"width": 1280, "height": 800}
        )

        page = await context.new_page()

        # Open GC thread
        await page.goto(f"https://www.instagram.com/direct/t/{thread_id}/", timeout=60000)
        await page.wait_for_timeout(5000)

        i = 0

        while running_tasks.get(task_id):
            try:
                name = names[i % len(names)]

                # 🔹 Open conversation info
                await page.locator('svg[aria-label="Conversation information"]').click()
                await page.wait_for_timeout(2000)

                # 🔹 Click change group name
                await page.locator('div[aria-label="Change group name"]').click()
                await page.wait_for_timeout(1500)

                # 🔹 Input group name
                input_box = page.locator('input[aria-label="Group name"]')
                await input_box.fill("")
                await input_box.type(name, delay=60)

                # 🔹 Save button
                save_btn = page.locator('div[role="button"]:has-text("Save")')
                await save_btn.click()

                await page.wait_for_timeout(2000)

                i += 1
                await asyncio.sleep(delay)

            except Exception as e:
                # Fail-safe sleep (anti-ban)
                await asyncio.sleep(delay)

        await browser.close()