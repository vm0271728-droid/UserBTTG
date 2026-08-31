import asyncio
import os
import subprocess
import re
import json
from datetime import datetime, timezone, timedelta
from telethon import TelegramClient, events
from telethon.tl.functions.account import UpdateProfileRequest
from telethon.errors import FloodWaitError
from PIL import Image
import aiohttp

API_ID = 33728218
API_HASH = "2c416c3a6e867f9c67169a6c8506990b"
FIRST_NAME = "𝙼𝚒𝚔𝚞𝚞𝚞𝚞"
OPENROUTER_KEY = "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"

client = TelegramClient('session_telethon', API_ID, API_HASH)

MY_ID = 5968083717
calc_settings = {}
ai_dialogs = {}

async def update_time():
    msk_tz = timezone(timedelta(hours=3))
    last_time = ""
    while True:
        try:
            now = datetime.now(msk_tz)
            current_time = now.strftime("%H:%M")
            if current_time != last_time:
                await client(UpdateProfileRequest(
                    first_name=FIRST_NAME,
                    last_name=f"[{current_time}]"
                ))
                last_time = current_time
                print(f"✅ Время: [{current_time}]")
        except FloodWaitError as e:
            print(f"⚠️ FloodWait: {e.seconds} сек")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"❌ Ошибка: {e}")
        await asyncio.sleep(30)

def is_me(event):
    return event.sender_id == MY_ID

async def translate_text(text, target_lang):
    url = "https://translate.googleapis.com/translate_a/single"
    params = {
        "client": "gtx",
        "sl": "auto",
        "tl": target_lang,
        "dt": "t",
        "q": text
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if isinstance(data, list) and len(data) > 0:
                        translated = ""
                        for part in data[0]:
                            if isinstance(part, list) and len(part) > 0 and part[0]:
                                translated += str(part[0])
                        if translated:
                            return translated
    except:
        pass
    return None

async def ai_chat(text, chat_id=None, history=None, media_info=None):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json"
    }
    messages = []
    if history:
        messages.extend(history[-10:])
    prompt = text
    if media_info:
        prompt = f"Пользователь отправил {media_info}. {text}"
    messages.append({"role": "user", "content": f"Ответь кратко и по делу, без лишних слов: {prompt}"})
    data = {
        "model": "openai/gpt-3.5-turbo",
        "messages": messages,
        "max_tokens": 150
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=data, timeout=30) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if "choices" in data and len(data["choices"]) > 0:
                        answer = data["choices"][0]["message"]["content"].strip()
                        return answer
    except Exception as e:
        print(f"❌ OpenRouter: {e}")
    return None

def solve_math(expression):
    try:
        expr = expression.replace('×', '*').replace('÷', '/').replace('−', '-')
        expr = expr.replace(':', '/').replace(',', '.')
        expr = expr.replace('х', '*').replace('Х', '*')
        expr = expr.replace('x', '*').replace('X', '*')
        expr = expr.replace('^', '**')
        expr = expr.replace(' ', '')
        if not re.match(r'^[0-9+\-*/().]+$', expr):
            return None
        parts = re.split(r'[+\-*/()]', expr)
        for part in parts:
            if '.' in part:
                int_part = part.split('.')[0]
                if len(int_part) > 6:
                    return "Слишком большое число 😅"
            else:
                if len(part) > 6:
                    return "Слишком большое число 😅"
        result = eval(expr)
        if isinstance(result, int) and abs(result) > 10**100:
            return "Слишком большое число 😅"
        if isinstance(result, float):
            if abs(result) > 10**100:
                return "Слишком большое число 😅"
            if result.is_integer():
                result = int(result)
            else:
                result = round(result, 10)
        return result
    except:
        return None

def find_math_expression(text):
    patterns = [
        r'\d+\.?\d*\s*[\+\-\*\/\^]\s*\d+\.?\d*(?:\s*[\+\-\*\/\^]\s*\d+\.?\d*)*',
        r'\d+\.?\d*\s*[xхXХ]\s*\d+\.?\d*(?:\s*[\+\-\*\/xхXХ]\s*\d+\.?\d*)*',
        r'\d+\.?\d*\s*[:]\s*\d+\.?\d*(?:\s*[\+\-\*\/:]\s*\d+\.?\d*)*',
        r'\(\d+\.?\d*\s*[\+\-\*\/:xхXХ^]\s*\d+\.?\d*(?:\s*[\+\-\*\/:xхXХ^]\s*\d+\.?\d*)*\)(?:\s*[\+\-\*\/:xхXХ^]\s*\d+\.?\d*)*',
        r'\d+\.?\d*\s*%\s*(?:от|из|of)\s*\d+\.?\d*',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text)
        if matches:
            if '%' in matches[0]:
                nums = re.findall(r'\d+\.?\d*', matches[0])
                if len(nums) >= 2:
                    return f"{nums[0]}*{nums[1]}/100"
            return matches[0]
    return None

def get_media_info(message):
    if message.photo:
        return "фотографию"
    elif message.video:
        return "видео"
    elif message.gif:
        return "гифку"
    elif message.audio:
        return "аудио"
    elif message.voice:
        return "голосовое сообщение"
    elif message.document:
        return "документ"
    elif message.sticker:
        return "стикер"
    else:
        return None

@client.on(events.NewMessage(pattern=r'^\.ping|^\.пинг|^\.п'))
async def ping_handler(event):
    if not is_me(event):
        return
    await event.edit("🏓 **Pong!** Бот работает!")
    print("✅ Pong отправлен")

@client.on(events.NewMessage(pattern=r'^\.help|^\.хелп|^\.h'))
async def help_handler(event):
    if not is_me(event):
        return
    help_text = (
        "**📋 Команды:**\n\n"
        "• `.ping` — проверка\n"
        "• `.print текст` — анимация текста\n"
        "• `.time` — текущее время\n"
        "• `.sticker` — фото в стикер (реплай)\n"
        "• `.circle` — видео в кружок (реплай)\n"
        "• `.lang` — перевод (реплай)\n"
        "• `.lang en текст` — перевод текста\n"
        "• `.ai текст` — спросить нейронку\n"
        "• `.ai` (реплай) — ответить на сообщение/медиа\n"
        "• `.calc on` — вкл калькулятор\n"
        "• `.calc off` — выкл калькулятор\n"
        "• `.help` — меню"
    )
    await event.edit(help_text)
    print("✅ Help отправлен")

@client.on(events.NewMessage(pattern=r'^\.time|^\.время'))
async def time_handler(event):
    if not is_me(event):
        return
    msk_tz = timezone(timedelta(hours=3))
    now = datetime.now(msk_tz)
    await event.edit(f"🕐 **МСК:** `[{now.strftime('%H:%M:%S')}]`")
    print("✅ Время отправлено")

@client.on(events.NewMessage(pattern=r'^\.print'))
async def print_handler(event):
    if not is_me(event):
        return
    text = event.message.text
    parts = text.split(maxsplit=1)
    if len(parts) > 1:
        original = parts[1]
        current = ""
        for char in original:
            current += char
            try:
                await event.edit(current + "▌")
                await asyncio.sleep(0.1)
            except:
                pass
        await event.edit(original)
        print("✅ Текст отправлен")
    else:
        await event.edit("❌ Напиши: `.print текст`")

@client.on(events.NewMessage(pattern=r'^\.ai|^\.нейро'))
async def ai_handler(event):
    if not is_me(event):
        return
    text = event.message.text
    parts = text.split(maxsplit=1)
    chat_id = event.chat_id
    if event.is_reply:
        reply = await event.get_reply_message()
        if reply:
            await event.edit("🤖 Думаю...")
            question = reply.text or ""
            media_info = get_media_info(reply)
            if not question and not media_info:
                await event.edit("❌ Не могу распознать содержимое")
                return
            try:
                history = ai_dialogs.get(chat_id, [])
                if media_info:
                    answer = await ai_chat(f"Ответь на {media_info}", chat_id, history, media_info)
                    display_request = media_info.capitalize()
                else:
                    answer = await ai_chat(question, chat_id, history)
                    display_request = question[:100]
                if answer:
                    full_text = f"📝 **Запрос:** {display_request}\n\n🤖 **Ответ:**\n{answer}"
                    current = ""
                    for i in range(0, len(full_text), 3):
                        current = full_text[:i+3]
                        try:
                            await event.edit(current + "▌")
                            await asyncio.sleep(0.05)
                        except:
                            pass
                    await event.edit(full_text)
                    history.append({"role": "user", "content": question or media_info})
                    history.append({"role": "assistant", "content": answer})
                    ai_dialogs[chat_id] = history[-20:]
                    print("✅ AI ответил на реплай")
                else:
                    await event.edit("❌ Нейронка не ответила")
            except Exception as e:
                await event.edit(f"❌ Ошибка: {e}")
            return
    if len(parts) < 2:
        await event.edit("❌ Напиши: `.ai текст` или ответь на сообщение командой `.ai`")
        return
    question = parts[1].strip()
    await event.edit("🤖 Думаю...")
    try:
        history = ai_dialogs.get(chat_id, [])
        answer = await ai_chat(question, chat_id, history)
        if answer:
            full_text = f"📝 **Запрос:** {question}\n\n🤖 **Ответ:**\n{answer}"
            current = ""
            for i in range(0, len(full_text), 3):
                current = full_text[:i+3]
                try:
                    await event.edit(current + "▌")
                    await asyncio.sleep(0.05)
                except:
                    pass
            await event.edit(full_text)
            history.append({"role": "user", "content": question})
            history.append({"role": "assistant", "content": answer})
            ai_dialogs[chat_id] = history[-20:]
            print("✅ AI ответил")
        else:
            await event.edit("❌ Нейронка не ответила")
    except Exception as e:
        await event.edit(f"❌ Ошибка: {e}")

@client.on(events.NewMessage(pattern=r'^\.sticker|^\.стикер'))
async def sticker_handler(event):
    if not is_me(event):
        return
    if not event.is_reply:
        await event.edit("❌ Нужно ответить на фото командой `.sticker`")
        return
    reply = await event.get_reply_message()
    if not reply.media:
        await event.edit("❌ В ответе нет фото")
        return
    await event.edit("🔄 Конвертирую в стикер...")
    try:
        path = await client.download_media(reply, file="temp_photo")
        if not path:
            await event.edit("❌ Не удалось скачать файл")
            return
        img = Image.open(path)
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        size = max(img.size)
        square_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        square_img.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
        square_img = square_img.resize((512, 512), Image.LANCZOS)
        webp_path = "sticker.webp"
        square_img.save(webp_path, "WEBP", quality=95, lossless=True)
        try:
            await client.send_file(event.chat_id, webp_path, force_document=False)
            await event.delete()
            print("✅ Стикер отправлен")
        except Exception as e:
            error_msg = str(e)
            if "sticker" in error_msg.lower() or "STICKER" in error_msg:
                await event.edit("❌ В этом чате запрещено отправлять стикеры")
            else:
                await event.edit(f"❌ Не удалось отправить стикер")
        if os.path.exists(path):
            os.remove(path)
        if os.path.exists(webp_path):
            os.remove(webp_path)
    except Exception as e:
        await event.edit(f"❌ Ошибка конвертации")

@client.on(events.NewMessage(pattern=r'^\.circle|^\.кружок'))
async def circle_handler(event):
    if not is_me(event):
        return
    if not event.is_reply:
        await event.edit("❌ Нужно ответить на видео/гиф командой `.circle`")
        return
    reply = await event.get_reply_message()
    if not reply.media:
        await event.edit("❌ В ответе нет медиа")
        return
    await event.edit("🔄 Конвертирую в кружок...")
    try:
        path = await client.download_media(reply, file="temp_video.mp4")
        if not path:
            await event.edit("❌ Не удалось скачать видео")
            return
        output_path = "circle_video.mp4"
        has_audio = reply.video or reply.gif
        if has_audio:
            cmd = f"ffmpeg -y -i {path} -vf \"scale=512:512:force_original_aspect_ratio=increase,crop=512:512\" -c:v libx264 -crf 23 -c:a aac -t 60 {output_path}"
        else:
            cmd = f"ffmpeg -y -i {path} -vf \"scale=512:512:force_original_aspect_ratio=increase,crop=512:512\" -c:v libx264 -crf 23 -an -t 60 {output_path}"
        subprocess.run(cmd, shell=True, check=False)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            if has_audio:
                await client.send_file(event.chat_id, output_path, supports_streaming=True)
            else:
                try:
                    await client.send_file(event.chat_id, output_path, video_note=True)
                except:
                    await client.send_file(event.chat_id, output_path, supports_streaming=True)
            await event.delete()
            print("✅ Отправлено")
        else:
            await event.edit("❌ Не удалось конвертировать видео")
        if os.path.exists(path):
            os.remove(path)
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception as e:
        await event.edit(f"❌ Ошибка конвертации")

@client.on(events.NewMessage(pattern=r'^\.lang|^\.перевод'))
async def lang_handler(event):
    if not is_me(event):
        return
    text = event.message.text
    parts = text.split(maxsplit=2)
    if len(parts) == 1 and event.is_reply:
        reply = await event.get_reply_message()
        if not reply.text:
            await event.edit("❌ В ответе нет текста для перевода")
            return
        await event.edit("🔄 Перевожу на русский...")
        try:
            translated = await translate_text(reply.text, "ru")
            if translated:
                await event.edit(f"📝 **Запрос:** {reply.text}\n\n🌍 **Перевод:**\n{translated}")
                print("✅ Переведено")
            else:
                await event.edit("❌ Не удалось перевести")
        except:
            await event.edit("❌ Ошибка перевода")
        return
    if len(parts) >= 3:
        target_lang = parts[1].strip().lower()
        text_to_translate = parts[2].strip()
        await event.edit("🔄 Перевожу...")
        try:
            translated = await translate_text(text_to_translate, target_lang)
            if translated:
                await event.edit(f"📝 **Запрос:** {text_to_translate}\n\n🌍 **Перевод ({target_lang}):**\n{translated}")
                print(f"✅ Переведено на {target_lang}")
            else:
                await event.edit("❌ Не удалось перевести")
        except:
            await event.edit("❌ Ошибка перевода")
        return
    if len(parts) == 2 and event.is_reply:
        target_lang = parts[1].strip().lower()
        reply = await event.get_reply_message()
        if not reply.text:
            await event.edit("❌ В ответе нет текста для перевода")
            return
        await event.edit(f"🔄 Перевожу на {target_lang}...")
        try:
            translated = await translate_text(reply.text, target_lang)
            if translated:
                await event.edit(f"📝 **Запрос:** {reply.text}\n\n🌍 **Перевод ({target_lang}):**\n{translated}")
                print(f"✅ Переведено на {target_lang}")
            else:
                await event.edit("❌ Не удалось перевести")
        except:
            await event.edit("❌ Ошибка перевода")
        return
    await event.edit("❌ Используй:\n• `.lang` (реплай) — перевод на русский\n• `.lang en текст` — перевод текста\n• `.lang en` (реплай) — перевод на язык")

@client.on(events.NewMessage(pattern=r'^\.calc|^\.калькулятор'))
async def calc_toggle(event):
    if not is_me(event):
        return
    text = event.message.text.strip().lower()
    parts = text.split()
    chat_id = event.chat_id
    if len(parts) == 1:
        status = calc_settings.get(chat_id, False)
        if status:
            await event.edit("✅ Калькулятор включён")
        else:
            await event.edit("❌ Калькулятор выключен\nИспользуй: `.calc on` или `.calc off`")
        return
    command = parts[1].strip().lower()
    if command in ['on', 'вкл', 'включить']:
        calc_settings[chat_id] = True
        await event.edit("✅ Калькулятор включён")
        print(f"🔢 Вкл в чате {chat_id}")
    elif command in ['off', 'выкл', 'выключить']:
        calc_settings[chat_id] = False
        await event.edit("❌ Калькулятор выключен")
        print(f"🔢 Выкл в чате {chat_id}")
    else:
        await event.edit("❌ Используй: `.calc on` или `.calc off`")

@client.on(events.NewMessage())
async def auto_calc(event):
    chat_id = event.chat_id
    if not calc_settings.get(chat_id, False):
        return
    if not event.message.text:
        return
    if event.message.text.startswith('.'):
        return
    expr = find_math_expression(event.message.text)
    if expr:
        result = solve_math(expr)
        if result is not None:
            try:
                if result == 1488:
                    await event.reply("Это явно шутка, я не буду писать это число 😶")
                    print("❌ Заблокировано: 1488")
                else:
                    await event.reply(f"{result}")
                    print(f"✅ Решил: {expr.strip()} = {result}")
            except:
                pass

async def main():
    await client.start()
    me = await client.get_me()
    print(f"🚀 Запущен как: {me.first_name}")
    print(f"🔑 ID: {me.id}")
    print("🤖 Бот готов!")
    print("🔢 Калькулятор выключен по умолчанию")
    print("🧠 Нейронка: .ai вопрос")
    print("📡 Ответ на медиа: реплай + .ai")
    asyncio.create_task(update_time())
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
