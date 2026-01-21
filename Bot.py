import asyncio
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from playwright.async_api import async_playwright
from worker import gc_rename_loop, running_tasks

# ================= CONFIG =================

TG_TOKEN = "8596251876:AAHqkuTcp7kIPYtCBVO_7wd5_63QMaX96PM"
IG_SESSION_STATE = "sessions/ig_web.json"

# ================= MEMORY =================

user_delay = {}        # chat_id -> delay
gc_cache = {}          # chat_id -> list of gcs
user_state = {}        # chat_id -> state
selected_gc = {}       # chat_id -> gc data

# ================= DELAY CMD =================

async def delay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        sec = int(context.args[0])
        if sec < 0.1:
            await update.message.reply_text("❌ Minimum delay is 0.1 seconds")
            return

        user_delay[update.effective_chat.id] = sec
        await update.message.reply_text(f"✅ Delay set to {sec} seconds")

    except:
        await update.message.reply_text("Usage: /delay <seconds>")

# ================= FETCH GCs =================

async def attack(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if chat_id not in user_delay:
        await update.message.reply_text("⚠️ Set delay first using /delay")
        return

    await update.message.reply_text("📥 Fetching GC please wait...")

    groups = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context_pw = await browser.new_context(
            storage_state=IG_SESSION_STATE
        )
        page = await context_pw.new_page()

        await page.goto("https://www.instagram.com/direct/inbox/", timeout=60000)
        await page.wait_for_timeout(6000)

        threads = await page.locator('a[href^="/direct/t/"]').all()

        for t in threads[:15]:
            try:
                href = await t.get_attribute("href")
                thread_id = href.split("/direct/t/")[1].strip("/")

                title_el = t.locator("span")
                title = await title_el.first.inner_text()
                title = title if title else "Untitled GC"

                groups.append({
                    "id": thread_id,
                    "title": title
                })

                if len(groups) >= 10:
                    break
            except:
                continue

        await browser.close()

    if not groups:
        await update.message.reply_text("❌ No group chats found")
        return

    msg = "📃 *Select a Group Chat*\n\n"
    for i, g in enumerate(groups, 1):
        msg += f"{i}. {g['title']}\n"

    msg += "\nSend the number of GC"

    gc_cache[chat_id] = groups
    user_state[chat_id] = "WAIT_GC_SELECT"

    await update.message.reply_text(msg, parse_mode="Markdown")

# ================= TEXT HANDLER =================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    # -------- GC selection --------
    if user_state.get(chat_id) == "WAIT_GC_SELECT":
        try:
            idx = int(text) - 1
            chosen = gc_cache[chat_id][idx]
            selected_gc[chat_id] = chosen
            user_state[chat_id] = "WAIT_NAMES"

            await update.message.reply_text(
                f"✅ Selected GC:\n{chosen['title']}\n\n"
                "Now send names separated by & (min 2)"
            )
        except:
            await update.message.reply_text("❌ Invalid selection")
        return

    # -------- Name input --------
    if user_state.get(chat_id) == "WAIT_NAMES":
        names = [n.strip() for n in text.split("&") if n.strip()]

        if len(names) < 2:
            await update.message.reply_text("❌ Minimum 2 names required")
            return

        thread_id = selected_gc[chat_id]["id"]
        delay = user_delay[chat_id]

        task_id = f"{chat_id}_{thread_id}"
        running_tasks[task_id] = True

        asyncio.create_task(
            gc_rename_loop(
                task_id=task_id,
                thread_id=thread_id,
                names=names,
                delay=delay,
                session_state=IG_SESSION_STATE
            )
        )

        user_state.pop(chat_id, None)

        await update.message.reply_text(
            "🔥 GC rename started\n"
            "Loop will run until bot stops"
        )

# ================= MAIN =================

def main():
    app = ApplicationBuilder().token(TG_TOKEN).build()

    app.add_handler(CommandHandler("delay", delay_cmd))
    app.add_handler(CommandHandler("attack", attack))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("[+] Bot started")
    app.run_polling()

if __name__ == "__main__":
    main()