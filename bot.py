import os
import logging
import asyncio
import asyncpg
import time
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import Update, InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.getenv("BOT_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")
GROUP_CHAT_ID = -1003959716659
ANKET_BOT_USERNAME = "devilspalace_anket_bot"
TECH_SUPPORT_URL = "https://t.me/texpod_devil_bot"

# Опционально: если задашь отдельные ID веток
THREAD_SUPPORT_UNI = int(os.getenv("THREAD_SUPPORT_UNI", "0")) or None
THREAD_CHAT = int(os.getenv("THREAD_CHAT", "0")) or None

# Айди веток для личных сообщений
THREAD_LUNA = 28531
THREAD_LYUT = 28530
THREAD_GENERAL = 28553
THREAD_RUSY = 28533
THREAD_BUSIN = 28539
THREAD_LILIT = 42176
THREAD_SIGA = 43559
THREAD_ANGELSK = 140213
THREAD_SMERTN = 136939
THREAD_POKL = 261057
THREAD_PROKL = 433561
THREAD_KEYA = 402725
THREAD_SAXAR = 433553
THREAD_AKIRA = 448378
THREAD_REV = 448383
THREAD_NEB = 487219
THREAD_CHERT = 500580
THREAD_KALYAN = 500587

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()

db_pool = None
BANNED_USERS = set()
REPORT_TO_BROADCAST = {}

WEBHOOK_PATH = f"/{TOKEN}"
WEBHOOK_URL = f"https://telegram-bot-pr8q.onrender.com{WEBHOOK_PATH}"


def get_start_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1. Поддержка (уни)", callback_data="menu_support_uni")],
        [InlineKeyboardButton(text="2. Общение", callback_data="menu_chat")],
        [InlineKeyboardButton(text="3. Реклама / Сотрудничество", callback_data="menu_ads")],
        [InlineKeyboardButton(text="4. Техподдержка бота", callback_data="menu_tech_support")],
        [InlineKeyboardButton(text="5. Анкетница", callback_data="menu_anket")],
    ])


async def init_db():
    global db_pool, BANNED_USERS
    if DATABASE_URL:
        try:
            db_pool = await asyncpg.create_pool(
                DATABASE_URL,
                min_size=1,
                max_size=5,
                max_inactive_connection_lifetime=300
            )
            logging.info("Успешное подключение к облачной базе данных!")
            
            async with db_pool.acquire() as connection:
                await connection.execute("""
                    CREATE TABLE IF NOT EXISTS banned_users (
                        user_id BIGINT PRIMARY KEY
                    );
                    CREATE TABLE IF NOT EXISTS user_tags (
                        user_id BIGINT PRIMARY KEY,
                        target_thread BIGINT
                    );
                    CREATE TABLE IF NOT EXISTS message_map (
                        forwarded_message_id BIGINT PRIMARY KEY,
                        user_id BIGINT
                    );
                    CREATE TABLE IF NOT EXISTS broadcast_messages (
                        id SERIAL PRIMARY KEY,
                        broadcast_id BIGINT,
                        user_id BIGINT,
                        message_id BIGINT
                    );
                    CREATE TABLE IF NOT EXISTS warnings (
                        id SERIAL PRIMARY KEY,
                        user_id BIGINT,
                        created_at DOUBLE PRECISION
                    );
                """)
                
                rows = await connection.fetch("SELECT user_id FROM banned_users")
                BANNED_USERS = set(row["user_id"] for row in rows)
            logging.info(f"Загружено забаненных пользователей из БД: {len(BANNED_USERS)}")
            
        except Exception as e:
            logging.error(f"Ошибка подключения к БД: {e}")


async def get_user_by_message(forwarded_msg_id: int):
    if not db_pool:
        return None
    async with db_pool.acquire() as connection:
        row = await connection.fetchrow("SELECT user_id FROM message_map WHERE forwarded_message_id = $1", forwarded_msg_id)
        return row["user_id"] if row else None


async def save_message_mapping(forwarded_msg_id: int, user_id: int):
    if not db_pool:
        return
    async with db_pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO message_map (forwarded_message_id, user_id) 
            VALUES ($1, $2) 
            ON CONFLICT (forwarded_message_id) 
            DO UPDATE SET user_id = $2
            """,
            forwarded_msg_id, user_id
        )


async def get_user_thread(user_id: int):
    if not db_pool:
        return THREAD_GENERAL
    async with db_pool.acquire() as connection:
        row = await connection.fetchrow("SELECT target_thread FROM user_tags WHERE user_id = $1", user_id)
        return row["target_thread"] if row else THREAD_GENERAL


async def save_user_thread(user_id: int, thread_id: int):
    if not db_pool:
        return
    async with db_pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO user_tags (user_id, target_thread) 
            VALUES ($1, $2) 
            ON CONFLICT (user_id) 
            DO UPDATE SET target_thread = $2
            """,
            user_id, thread_id
        )


async def get_all_users_for_broadcast():
    if not db_pool:
        return []
    async with db_pool.acquire() as connection:
        rows = await connection.fetch("SELECT user_id FROM user_tags UNION SELECT user_id FROM message_map")
        return [row["user_id"] for row in rows]


@dp.message(CommandStart())
async def start_handler(message: types.Message):
    welcome_text = """Напишите любое предложение 😌

❗️Правила ❗️
Система наказаний:
3 варна = бан. 
Решение принимает старшая администрация. 

1. Уважай личные границы 
Не запрашивай у администратора его личные данные (юзернейм, имя, возраст, город и т.д.).Администратор может поделиться только той информацией, которой посчитает нужным поделиться сам. Пожалуйста, не пытайся её вытягивать.

2. Обязательно отмечай своего админа 
Чтобы твоё сообщение не потерялось среди других веток, всегда ставьте персональный #тег своего администратора.
💢Важно: Сообщение без тега = Варн

3. Помни, что админы - тоже люди 
У администраторов есть личное время, учеба, работа и потребность в отдыхе. Если вы написали ночью или в выходной, не получил ответ мгновенно - не переживай, тебе обязательно ответят, как только появятся силы и возможность.

4. Меняй администратора разумно.
Сменить админа без веской причины нельзя. У тебя есть всего 3 попытки. 
После этого придется выбирать только из тех, кто вам уже взял. Игнорирование этого правила или злоупотребление функцией может привести к бану.

5. Проявляй терпение при паузах и рестах.
Если администратор не отвечает - он может быть занят или взять короткий перерыв. Если админ ушел в «рест», пожалуйста, дождись его возвращения или разумно смени его на временного. Администрации тоже необходим отдых, чтобы помогать вам с новыми силами.

ПОЛЕЗНЫЕ ССЫЛКИ:
 
★ТГК - https://t.me/devilspalac
★Техподдержка - @texpod_devil_bot

★Отзовик - https://t.me/devilpalaceotzv

★Трекер - Онлайн (в каком статусе админы) https://t.me/trekerdevilpl

★Общалка, можно пообщаться с другими пользователями и найти общие схожести - https://t.me/+2_XAxkz6LMszOWEy

Незнание правил не освобождает вас от ответственности.
Владелец #Люц
Совладелец #Аид

Выберите цель обращения:"""
    await message.answer(welcome_text, reply_markup=get_start_menu_keyboard())


@dp.callback_query(F.data.startswith("menu_"))
async def handle_start_menu_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if user_id in BANNED_USERS:
        await callback.answer("Вы забанены администратором", show_alert=True)
        return

    action = callback.data

    if action == "menu_support_uni":
        target_thread = THREAD_SUPPORT_UNI or THREAD_GENERAL
        await save_user_thread(user_id, target_thread)
        await callback.message.answer("Выбрано: «Поддержка (уни)». Напишите ваше обращение — оно попадёт в котелок.")
        await callback.answer()

    elif action == "menu_chat":
        target_thread = THREAD_CHAT or THREAD_GENERAL
        await save_user_thread(user_id, target_thread)
        await callback.message.answer("Выбрано: «Общение». Напишите ваше сообщение — оно попадёт в котелок.")
        await callback.answer()

    elif action == "menu_ads":
        await save_user_thread(user_id, THREAD_LYUT)
        await callback.message.answer("Выбрано: «Реклама / Сотрудничество». Ваше обращение будет направлено в ветку #Люц.")
        await callback.answer()

    elif action == "menu_tech_support":
        await callback.message.answer(f"По вопросам тех поддержки перейдите на {TECH_SUPPORT_URL}")
        await callback.answer()

    elif action == "menu_anket":
        await callback.message.answer(f"Для отправки анкеты перейдите на https://t.me/{ANKET_BOT_USERNAME}")
        await callback.answer()


@dp.message(F.chat.type == "private")
async def forward_to_group(message: types.Message):
    if not GROUP_CHAT_ID:
        return
    
    user_id = message.from_user.id

    if user_id in BANNED_USERS:
        await message.answer("Вы забанены администратором")
        return
    
    text = message.text or message.caption or ""
    text_lower = text.lower()

    target_thread = None
    if "#луна" in text_lower:
        target_thread = THREAD_LUNA
    elif "#люц" in text_lower:
        target_thread = THREAD_LYUT
    elif "#аид" in text_lower or "#русy" in text_lower:
        target_thread = THREAD_RUSY
    elif "#тень" in text_lower:
        target_thread = THREAD_BUSIN
    elif "#лилит" in text_lower:
        target_thread = THREAD_LILIT
    elif "#пушистый" in text_lower:
        target_thread = THREAD_SIGA
    elif "#ангельская" in text_lower:
        target_thread = THREAD_ANGELSK
    elif "#смертная" in text_lower:
        target_thread = THREAD_SMERTN
    elif "#проклятый" in text_lower:
        target_thread = THREAD_PROKL
    elif "#зейд" in text_lower:
        target_thread = THREAD_POKL
    elif "#кейа" in text_lower:
        target_thread = THREAD_KEYA
    elif "#сахарок" in text_lower:
        target_thread = THREAD_SAXAR
    elif "#акира" in text_lower:
        target_thread = THREAD_AKIRA
    elif "#реверт" in text_lower:
        target_thread = THREAD_REV
    elif "#небожитель" in text_lower:
        target_thread = THREAD_NEB
    elif "#чертик" in text_lower:
        target_thread = THREAD_CHERT
    elif "#кальянский" in text_lower:
        target_thread = THREAD_KALYAN


    if target_thread:
        await save_user_thread(user_id, target_thread)
    else:
        target_thread = await get_user_thread(user_id)

    try:
        forwarded = await message.forward(
            chat_id=GROUP_CHAT_ID,
            message_thread_id=target_thread
        )
        await save_message_mapping(forwarded.message_id, user_id)
    except Exception as e:
        logging.error(f"ОШИБКА ПЕРЕСЫЛКИ: {e}")
        try:
            forwarded = await message.forward(
                chat_id=GROUP_CHAT_ID,
                message_thread_id=THREAD_GENERAL
            )
            await save_message_mapping(forwarded.message_id, user_id)
        except Exception:
            pass


@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def group_router(message: types.Message):
    if message.from_user.id == bot.id:
        return

    text = message.text or message.caption or ""
    clean_text = text.strip()
    
    if clean_text.startswith("/bc") or clean_text.startswith("/broadcast"):
        asyncio.create_task(handle_direct_broadcast(message))
        await message.reply("🚀 Рассылка запущена в фоновом режиме...")
        return

    if clean_text.startswith("/delbc"):
        await handle_delete_broadcast(message)
        try:
            await message.delete()
        except Exception:
            pass
        return

    if clean_text.startswith("/banpz"):
        await handle_ban(message)
        try:
            await message.delete()
        except Exception:
            pass
        return
    elif clean_text.startswith("/unbanpz"):
        await handle_unban(message)
        try:
            await message.delete()
        except Exception:
            pass
        return
    elif clean_text.startswith("/warnpz"):
        await handle_warn(message)
        try:
            await message.delete()
        except Exception:
            pass
        return

    if message.reply_to_message and (clean_text.startswith("/") or clean_text.startswith("//")):
        await message.reply("Error command.")
        return
    
    if clean_text.startswith("/") or clean_text.startswith("//"):
        return

    if not message.reply_to_message:
        return

    reply_to_id = message.reply_to_message.message_id
    user_id = await get_user_by_message(reply_to_id)

    if user_id:
        try:
            await bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )
        except Exception as e:
            err_str = str(e).lower()
            if "blocked" in err_str or "deactivated" in err_str or "forbidden" in err_str:
                await message.reply("Bot was blocked by this user.")
            else:
                logging.error(f"Ошибка ответа пользователю: {e}")


async def handle_ban(message: types.Message):
    if not message.reply_to_message:
        return
    user_id = await get_user_by_message(message.reply_to_message.message_id)
    if not user_id:
        return

    if db_pool:
        async with db_pool.acquire() as connection:
            await connection.execute(
                "INSERT INTO banned_users (user_id) VALUES ($1) ON CONFLICT (user_id) DO NOTHING",
                user_id
            )
    BANNED_USERS.add(user_id)
    await message.reply(f"🚫 Пользователь (`{user_id}`) забанен.")
    try:
        await bot.send_message(chat_id=user_id, text="Вы забанены администратором")
    except Exception:
        pass


async def handle_unban(message: types.Message):
    if not message.reply_to_message:
        return
    user_id = await get_user_by_message(message.reply_to_message.message_id)
    if not user_id:
        return

    if user_id in BANNED_USERS:
        if db_pool:
            async with db_pool.acquire() as connection:
                await connection.execute("DELETE FROM banned_users WHERE user_id = $1", user_id)
        BANNED_USERS.remove(user_id)
        await message.reply(f"✅ Пользователь (`{user_id}`) разбанен.")


async def handle_warn(message: types.Message):
    if not message.reply_to_message:
        return
    user_id = await get_user_by_message(message.reply_to_message.message_id)
    if not user_id:
        return

    current_time = time.time()
    week_ago = current_time - (7 * 24 * 60 * 60)

    if db_pool:
        async with db_pool.acquire() as connection:
            await connection.execute(
                "DELETE FROM warnings WHERE user_id = $1 AND created_at < $2",
                user_id, week_ago
            )
            await connection.execute(
                "INSERT INTO warnings (user_id, created_at) VALUES ($1, $2)",
                user_id, current_time
            )
            row = await connection.fetchrow(
                "SELECT COUNT(*) as count FROM warnings WHERE user_id = $1 AND created_at >= $2",
                user_id, week_ago
            )
            warn_count = row["count"] if row else 1

        if warn_count >= 3:
            async with db_pool.acquire() as connection:
                await connection.execute(
                    "INSERT INTO banned_users (user_id) VALUES ($1) ON CONFLICT (user_id) DO NOTHING",
                    user_id
                )
                await connection.execute("DELETE FROM warnings WHERE user_id = $1", user_id)
            BANNED_USERS.add(user_id)
            await message.reply(f"🚫 Пользователь (`{user_id}`) накопил 3 предупреждения и автоматически забанен.")
            try:
                await bot.send_message(chat_id=user_id, text="Вы забанены администратором")
            except Exception:
                pass
        else:
            left = 3 - warn_count
            await message.reply(f"⚠️ Пользователю (`{user_id}`) выдан варн. Активных предупреждений: {warn_count}/3.")
            try:
                await bot.send_message(
                    chat_id=user_id,
                    text=f"⚠️ Вам выдано предупреждение ({warn_count}/3). До бана осталось предупреждений: {left}."
                )
            except Exception:
                pass


async def handle_direct_broadcast(message: types.Message):
    try:
        original_text = message.text or message.caption or ""
        entities = message.entities or message.caption_entities or []
        
        shift = 0
        if original_text.startswith("/bc"):
            shift = 3
        elif original_text.startswith("/broadcast"):
            shift = 10

        remaining = original_text[shift:]
        lstripped_count = len(remaining) - len(remaining.lstrip())
        total_shift = shift + lstripped_count
        clean_text = remaining.lstrip()

        adjusted_entities = []
        if entities:
            for entity in entities:
                new_offset = entity.offset - total_shift
                if new_offset >= 0:
                    adjusted_entities.append(
                        types.MessageEntity(
                            type=entity.type,
                            offset=new_offset,
                            length=entity.length,
                            url=entity.url,
                            user=entity.user,
                            language=entity.language,
                            custom_emoji_id=getattr(entity, 'custom_emoji_id', None)
                        )
                    )

        db_users = await get_all_users_for_broadcast()
        all_users = list(set(db_users) - BANNED_USERS)
        
        if not all_users:
            await message.reply("❌ Нет пользователей для рассылки в базе данных.")
            return

        broadcast_id = int(time.time())
        success_count = 0
        blocked_count = 0
        
        broadcast_records = []

        for uid in all_users:
            try:
                if message.photo:
                    photo_file_id = message.photo[-1].file_id
                    sent_msg = await bot.send_photo(
                        chat_id=uid,
                        photo=photo_file_id,
                        caption=clean_text,
                        caption_entities=adjusted_entities
                    )
                elif message.video:
                    video_file_id = message.video.file_id
                    sent_msg = await bot.send_video(
                        chat_id=uid,
                        video=video_file_id,
                        caption=clean_text,
                        caption_entities=adjusted_entities
                    )
                else:
                    sent_msg = await bot.send_message(
                        chat_id=uid,
                        text=clean_text,
                        entities=adjusted_entities
                    )

                if sent_msg:
                    broadcast_records.append((broadcast_id, uid, sent_msg.message_id))
                
                success_count += 1
            except Exception as e:
                err_str = str(e).lower()
                if "blocked" in err_str or "deactivated" in err_str or "forbidden" in err_str:
                    blocked_count += 1
            
            await asyncio.sleep(0.04)

        if db_pool and broadcast_records:
            try:
                async with db_pool.acquire() as connection:
                    await connection.executemany(
                        "INSERT INTO broadcast_messages (broadcast_id, user_id, message_id) VALUES ($1, $2, $3)",
                        broadcast_records
                    )
            except Exception as e:
                logging.error(f"Ошибка сохранения логов рассылки в БД: {e}")

        report_msg = await message.reply(
            f"✅ **Рассылка завершена.**\n\n"
            f"📬 Получили сообщение: **{success_count}**\n"
            f"🚫 Заблокировали бота: **{blocked_count}**\n\n"
            f"🆔 ID рассылки: `{broadcast_id}`\n"
            f"*(Чтобы удалить ее у всех, сделайте Reply на этот отчет и напишите `/delbc`)*"
        )
        REPORT_TO_BROADCAST[report_msg.message_id] = broadcast_id
    except Exception as e:
        logging.error(f"Ошибка в процессе рассылки: {e}")


async def handle_delete_broadcast(message: types.Message):
    broadcast_id_to_delete = None

    if message.reply_to_message and message.reply_to_message.message_id in REPORT_TO_BROADCAST:
        broadcast_id_to_delete = REPORT_TO_BROADCAST[message.reply_to_message.message_id]

    if not broadcast_id_to_delete:
        await message.reply("⚠️ Сделайте Reply на сообщение с отчетом о рассылке и напишите `/delbc`")
        return

    if not db_pool:
        return

    async with db_pool.acquire() as connection:
        rows = await connection.fetch("SELECT user_id, message_id FROM broadcast_messages WHERE broadcast_id = $1", broadcast_id_to_delete)
        
    if not rows:
        await message.reply("❌ Рассылка не найдена.")
        return

    deleted_count = 0
    for row in rows:
        try:
            await bot.delete_message(chat_id=row["user_id"], message_id=row["message_id"])
            deleted_count += 1
            await asyncio.sleep(0.02)
        except Exception:
            pass

    async with db_pool.acquire() as connection:
        await connection.execute("DELETE FROM broadcast_messages WHERE broadcast_id = $1", broadcast_id_to_delete)

    await message.reply(f"🗑 Рассылка удалена у **{deleted_count}** пользователей.")


async def handle_webhook(request: web.Request):
    try:
        data = await request.json()
        telegram_update = Update(**data)
        await dp.feed_update(bot=bot, update=telegram_update)
        return web.Response(status=200)
    except Exception as e:
        logging.error(f"Ошибка вебхука: {e}")
        return web.Response(status=500)


async def handle_ping(request: web.Request):
    return web.Response(text="Бот работает!")


async def main():
    await init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await bot.set_webhook(WEBHOOK_URL, allowed_updates=["message", "callback_query"])

    app = web.Application()
    app.router.add_post(WEBHOOK_PATH, handle_webhook)
    app.router.add_get("/", handle_ping)

    port = int(os.environ.get("PORT", 10000))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
