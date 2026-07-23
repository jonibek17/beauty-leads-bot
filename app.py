import asyncio
import logging
import os
import re
import html
from urllib.parse import urlparse
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from supabase import acreate_client, AsyncClient
import httpx

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Initialize global router
router = Router()

# Global Supabase client
supabase: AsyncClient = None

def extract_instagram_username(url: str) -> str:
    """
    Extracts the Instagram username from the URL path, ignoring common non-username paths.
    """
    try:
        parsed = urlparse(url)
        # Ensure we are looking at instagram.com domain
        if "instagram.com" not in parsed.netloc:
            return None
        
        # Path is like /username/ or /username/p/post_id
        path = parsed.path.strip("/")
        segments = [s for s in path.split("/") if s]
        if not segments:
            return None
        
        # Ignored path segments that are not usernames
        ignored = {
            "p", "reel", "reels", "stories", "tv", "explore", 
            "direct", "developer", "about", "blog", "jobs", 
            "help", "privacy", "terms", "directory"
        }
        
        first_segment = segments[0]
        if first_segment in ignored:
            return None
            
        # Instagram usernames can contain letters, numbers, periods, and underscores, up to 30 chars.
        if re.match(r"^[a-zA-Z0-9._]{1,30}$", first_segment):
            return first_segment
            
        return None
    except Exception as e:
        logger.debug(f"Failed to extract username from URL {url}: {e}")
        return None

def get_username(item: dict) -> str:
    """
    Attempts to get the Instagram username from the result link, title, or snippet.
    """
    url = item.get("link", "")
    title = item.get("title", "")
    snippet = item.get("snippet", "")
    
    # 1. Try URL path extraction
    u = extract_instagram_username(url)
    if u:
        return u
        
    # 2. Try regex match for @username in title
    match = re.search(r"@([a-zA-Z0-9._]{1,30})", title)
    if match:
        return match.group(1)
        
    # 3. Try regex match for @username in snippet
    match = re.search(r"@([a-zA-Z0-9._]{1,30})", snippet)
    if match:
        return match.group(1)
        
    return "unknown"

async def search_serper(query: str) -> list:
    """
    Performs search request to Serper API.
    Returns list of organic search results or None if query fails.
    """
    url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "q": f"site:instagram.com {query}",
        "num": 10
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, headers=headers, timeout=12.0)
            response.raise_for_status()
            data = response.json()
            return data.get("organic", [])
        except Exception as e:
            logger.error(f"Serper API request failed: {e}")
            return None

@router.message(Command("start"))
@router.message(Command("help"))
async def cmd_start(message: Message):
    welcome_text = (
        "👋 <b>Привет! Я бот для поиска лидов в Instagram через Serper API.</b>\n\n"
        "Вот список доступных команд:\n\n"
        "🔍 <code>/find [запрос]</code> — Поиск Instagram-аккаунтов по вашему запросу. Найденные аккаунты сохраняются в базу данных.\n"
        "📝 <code>/status [id] [статус]</code> — Обновить статус лида по его ID. Доступные статусы: <code>new</code>, <code>contacted</code>, <code>replied</code>, <code>purchased</code>.\n"
        "🆕 <code>/leads</code> — Показать все лиды со статусом <code>new</code>.\n"
        "📊 <code>/leads all</code> — Показать все лиды, сгруппированные по статусам."
    )
    await message.answer(welcome_text, parse_mode="HTML")

@router.message(Command("find"))
async def cmd_find(message: Message, command: CommandObject):
    query = command.args
    if not query:
        await message.answer(
            "⚠️ Пожалуйста, укажите запрос для поиска.\n"
            "Пример: <code>/find кондитерская Москва</code>",
            parse_mode="HTML"
        )
        return
        
    status_msg = await message.answer(
        f"🔍 Ищу Instagram-аккаунты по запросу: <b>{html.escape(query)}</b>...",
        parse_mode="HTML"
    )
    
    organic_results = await search_serper(query)
    
    if organic_results is None:
        await status_msg.edit_text("❌ Не удалось выполнить поиск, попробуйте позже.")
        return
        
    if not organic_results:
        await status_msg.edit_text("🔍 Поиск завершен. Результатов не найдено.")
        return
        
    saved_leads = []
    for item in organic_results:
        link = item.get("link", "")
        if not link:
            continue
            
        username = get_username(item)
        
        lead_id = None
        status = "new"
        
        try:
            # Try to insert new lead
            res = await supabase.table("leads").insert({
                "username": username,
                "link": link,
                "query": query,
                "status": "new"
            }).execute()
            
            if res.data:
                lead_id = res.data[0]["id"]
                status = res.data[0]["status"]
        except Exception as e:
            logger.info(f"Duplicate lead or insert error for link '{link}': {e}. Fetching existing...")
            # Let's fetch the existing lead to show the correct ID and status to the user
            try:
                fetch_res = await supabase.table("leads").select("id, status").eq("link", link).execute()
                if fetch_res.data:
                    lead_id = fetch_res.data[0]["id"]
                    status = fetch_res.data[0]["status"]
            except Exception as db_err:
                logger.error(f"Failed to fetch existing lead: {db_err}")
                
        if lead_id is not None:
            saved_leads.append({
                "id": lead_id,
                "username": username,
                "link": link,
                "status": status
            })
            
    if not saved_leads:
        await status_msg.edit_text("⚠️ Не удалось сохранить найденные результаты в базу данных.")
        return
        
    response_text = f"✅ <b>Результаты поиска ({len(saved_leads)} лидов):</b>\n\n"
    for idx, lead in enumerate(saved_leads, 1):
        username_display = f"@{lead['username']}" if lead['username'] != "unknown" else "Профиль"
        response_text += (
            f"{idx}. <b>{html.escape(username_display)}</b> (ID: <code>{lead['id']}</code>, статус: <code>{lead['status']}</code>)\n"
            f"🔗 {html.escape(lead['link'])}\n\n"
        )
        
    await status_msg.edit_text(response_text, parse_mode="HTML", disable_web_page_preview=True)

@router.message(Command("status"))
async def cmd_status(message: Message, command: CommandObject):
    args = command.args
    if not args:
        await message.answer(
            "⚠️ Недостаточно аргументов.\n"
            "Использование: <code>/status [id] [статус]</code>\n"
            "Допустимые статусы: <code>new</code>, <code>contacted</code>, <code>replied</code>, <code>purchased</code>",
            parse_mode="HTML"
        )
        return
        
    parts = args.split()
    if len(parts) < 2:
        await message.answer(
            "⚠️ Недостаточно аргументов.\n"
            "Использование: <code>/status [id] [статус]</code>",
            parse_mode="HTML"
        )
        return
        
    lead_id_str, status = parts[0], parts[1].lower()
    
    if not lead_id_str.isdigit():
        await message.answer("⚠️ ID лида должен быть числом.", parse_mode="HTML")
        return
        
    lead_id = int(lead_id_str)
    allowed_statuses = {"new", "contacted", "replied", "purchased"}
    
    if status not in allowed_statuses:
        await message.answer(
            f"⚠️ Недопустимый статус: <b>{html.escape(status)}</b>.\n"
            "Допустимые статусы: <code>new</code>, <code>contacted</code>, <code>replied</code>, <code>purchased</code>",
            parse_mode="HTML"
        )
        return
        
    try:
        res = await supabase.table("leads").update({"status": status}).eq("id", lead_id).execute()
        if res.data:
            await message.answer(
                f"✅ Статус лида с ID <code>{lead_id}</code> успешно обновлен на <b>{status}</b>.",
                parse_mode="HTML"
            )
        else:
            await message.answer(
                f"❌ Лид с ID <code>{lead_id}</code> не найден в базе данных.",
                parse_mode="HTML"
            )
    except Exception as e:
        logger.error(f"Error updating status: {e}")
        await message.answer("❌ Произошла ошибка при обновлении статуса в базе данных.", parse_mode="HTML")

@router.message(Command("leads"))
async def cmd_leads(message: Message, command: CommandObject):
    args = command.args
    
    is_all = False
    if args:
        parts = args.split()
        if parts[0].lower() == "all":
            is_all = True
            
    if is_all:
        try:
            res = await supabase.table("leads").select("id, username, link, status, created_at").order("created_at", desc=True).execute()
            leads = res.data
            
            if not leads:
                await message.answer("📭 В базе данных нет лидов.", parse_mode="HTML")
                return
                
            groups = {
                "new": [],
                "contacted": [],
                "replied": [],
                "purchased": []
            }
            
            for lead in leads:
                status = lead.get("status", "new")
                if status not in groups:
                    groups[status] = []
                groups[status].append(lead)
                
            response_text = "📊 <b>Все найденные лиды (по статусам):</b>\n\n"
            
            headers = {
                "new": "🆕 Новые (new)",
                "contacted": "📨 Связались (contacted)",
                "replied": "💬 Ответили (replied)",
                "purchased": "💰 Купили (purchased)"
            }
            
            for status_key, header in headers.items():
                group_leads = groups[status_key]
                response_text += f"<b>{header} ({len(group_leads)}):</b>\n"
                if not group_leads:
                    response_text += "<i>(пусто)</i>\n\n"
                    continue
                    
                for lead in group_leads:
                    username = lead.get("username", "unknown")
                    username_display = f"@{username}" if username != "unknown" else "Без юзернейма"
                    created_at = lead.get("created_at", "")
                    date_display = created_at[:16].replace("T", " ") if created_at else "—"
                    
                    response_text += (
                        f"• ID: <code>{lead['id']}</code> | <b>{html.escape(username_display)}</b>\n"
                        f"  🔗 <a href=\"{lead['link']}\">Ссылка</a> | Добавлен: {date_display}\n"
                    )
                response_text += "\n"
                
            await message.answer(response_text, parse_mode="HTML", disable_web_page_preview=True)
        except Exception as e:
            logger.error(f"Error fetching all leads: {e}")
            await message.answer("❌ Произошла ошибка при получении списка всех лидов.", parse_mode="HTML")
    else:
        try:
            res = await supabase.table("leads").select("id, username, link, created_at").eq("status", "new").order("created_at", desc=True).execute()
            leads = res.data
            
            if not leads:
                await message.answer("🆕 Новых лидов нет.", parse_mode="HTML")
                return
                
            response_text = f"🆕 <b>Список новых лидов ({len(leads)}):</b>\n\n"
            for lead in leads:
                username = lead.get("username", "unknown")
                username_display = f"@{username}" if username != "unknown" else "Без юзернейма"
                created_at = lead.get("created_at", "")
                date_display = created_at[:16].replace("T", " ") if created_at else "—"
                
                response_text += (
                    f"<b>ID:</b> <code>{lead['id']}</code> | <b>{html.escape(username_display)}</b>\n"
                    f"🔗 <a href=\"{lead['link']}\">{html.escape(lead['link'])}</a>\n"
                    f"📅 Добавлен: {date_display}\n\n"
                )
                
            await message.answer(response_text, parse_mode="HTML", disable_web_page_preview=True)
        except Exception as e:
            logger.error(f"Error fetching new leads: {e}")
            await message.answer("❌ Произошла ошибка при получении списка новых лидов.", parse_mode="HTML")

async def main():
    global supabase
    if not all([BOT_TOKEN, SERPER_API_KEY, SUPABASE_URL, SUPABASE_KEY]):
        logger.error("Missing required environment variables. Please check .env file.")
        return
        
    try:
        supabase = await acreate_client(SUPABASE_URL, SUPABASE_KEY)
        logger.info("Supabase client initialized.")
    except Exception as e:
        logger.error(f"Failed to initialize Supabase client: {e}")
        return

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    
    logger.info("Starting bot polling...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
