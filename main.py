import asyncio
import os
import subprocess
import re
import json
import base64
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
    params = {"client": "gtx", "sl": "auto", "tl": target_lang, "dt": "t", "q": text}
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

async def ai_chat_with_images(text, image_paths, history=None):
    """Отправляет несколько изображений в нейронку"""
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json"
    }
    
    content = [{"type": "text", "text": f"Опиши что на этих кадрах кратко: {text}"}]
    
    for path in image_paths:
        if os.path.exists(path):
            with open(path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}})
    
    messages = []
    if history:
        messages.extend(history[-5:])
    messages.append({"role": "user", "content": content})
    
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": messages,
        "max_tokens": 200
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=data, timeout=60) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if "choices" in data and len(data["choices"]) > 0:
                        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"❌ OpenRouter: {e}")
    return None

async def ai_chat(text, history=None):
    """Обычный текстовый запрос"""
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json"
    }
    messages = []
    if history:
        messages.extend(history[-10:])
    messages.append({"role": "user", "content": f"Ответь кратко и по делу: {text}"})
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
                        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"❌ OpenRouter: {e}")
    return None

def extract_frames(video_path, max_frames=3):
    """Извлекает кадры из видео"""
    frames = []
    try:
        # Создаём папку для кадров
        os.makedirs("frames", exist_ok=True)
        
        # Получаем длительность видео
        cmd = f"ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 {video_path}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        duration = float(result.stdout.strip()) if result.stdout.strip() else 3
        
        # Извлекаем кадры в разные моменты времени
        for i in range(max_frames):
            time_point = duration * (i + 1) / (max_frames + 1)
            frame_path = f"frames/frame_{i}.jpg"
            cmd = f"ffmpeg -y -ss {time_point} -i {video_path} -vframes 1 -q:v 2 {frame_path}"
            subprocess.run(cmd, shell=True, check=False, capture_output=True)
            if os.path.exists(frame_path) and os.path.getsize(frame_path) > 0:
                frames.append(frame_path)
    except Exception as e:
        print(f"❌ Ошибка извлечения кадров: {e}")
    return frames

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

@client.on(events.NewMessage(pattern=r'^\.ping|^\.пинг|^\.п'))
async def ping_handler(event):
    if not is_me(event):
        return
    await event.edit("🏓 **Pong!** Бот работает!")

@client.on(events.NewMessage(pattern=r'^\.help|^\.хелп|^\.h'))
async def help_handler(event):
    if not is_me(event):
        return
    help_text = (
        "**📋 Команды:**\n\n"
        "• `.ping` — проверка\n"
        "• `.time` — время + обновление ника\n"
        "• `.sticker` — фото в стикер (реплай)\n"
        "• `.circle` — видео в кружок (реплай)\n"
        "• `.lang` — перевод (реплай)\n"
        "• `.ai текст` — спросить нейронку\n"
        "• `.ai` (реплай на фото/видео) — распознать\n"
        "• `.calc on/off` — калькулятор\n"
        "• `.help` — меню"
    )
    await event.edit(help_text)

@client.on(events.NewMessage(pattern=r'^\.time|^\.время'))
async def time_handler(event):
    if not is_me(event):
        return
    msk_tz = timezone(timedelta(hours=3))
    now = datetime.now(msk_tz)
    current_time = now.strftime("%H:%M")
    try:
        await client(UpdateProfileRequest(
            first_name=FIRST_NAME,
            last_name=f"[{current_time}]"
        ))
        await event.edit(f"🕐 **МСК:** `[{now.strftime('%H:%M:%S')}]`\n✅ Ник обновлён")
    except FloodWaitError as e:
        await event.edit(f"🕐 **МСК:** `[{now.strftime('%H:%M:%S')}]`\n⚠️ Подожди {e.seconds} сек")
    except:
        await event.edit(f"🕐 **МСК:** `[{now.strftime('%H:%M:%S')}]`")

@client.on(events.NewMessage(pattern=r'^\.ai|^\.нейро'))
async def ai_handler(event):
    if not is_me(event):
        return
    text = event.message.text
    parts = text.split(maxsplit=1)
    chat_id = event.chat_id
    
    # Реплай на сообщение
    if event.is_reply:
        reply = await event.get_reply_message()
        if reply:
            await event.edit("🤖 Думаю...")
            
            question = "Что на этом?"
            if len(parts) > 1:
                question = parts[1]
            
            # Фото
            if reply.photo:
                try:
                    path = await client.download_media(reply, file="temp_ai_photo.jpg")
                    if path:
                        history = ai_dialogs.get(chat_id, [])
                        answer = await ai_chat_with_images(question, [path], history)
                        os.remove(path)
                        if answer:
                            await event.edit(f"📝 **Запрос:** {question}\n\n🤖 **Ответ:**\n{answer}")
                            history.append({"role": "user", "content": question})
                            history.append({"role": "assistant", "content": answer})
                            ai_dialogs[chat_id] = history[-20:]
                        else:
                            await event.edit("❌ Не удалось распознать фото")
                        return
                except Exception as e:
                    await event.edit(f"❌ Ошибка: {e}")
                    return
            
            # Видео или гифка
            if reply.video or reply.gif:
                try:
                    await event.edit("🎬 Скачиваю видео...")
                    path = await client.download_media(reply, file="temp_ai_video.mp4")
                    if path:
                        await event.edit("🎬 Извлекаю кадры...")
                        frames = extract_frames(path)
                        
                        if frames:
                            history = ai_dialogs.get(chat_id, [])
                            answer = await ai_chat_with_images(question, frames, history)
                            
                            # Чистим
                            os.remove(path)
                            for f in frames:
                                os.remove(f)
                            
                            if answer:
                                await event.edit(f"📝 **Запрос:** {question}\n\n🤖 **Ответ:**\n{answer}")
                                history.append({"role": "user", "content": question})
                                history.append({"role": "assistant", "content": answer})
                                ai_dialogs[chat_id] = history[-20:]
                            else:
                                await event.edit("❌ Не удалось распознать видео")
                        else:
                            os.remove(path)
                            await event.edit("❌ Не удалось извлечь кадры из видео")
                        return
                except Exception as e:
                    await event.edit(f"❌ Ошибка обработки видео: {e}")
                    return
            
            # Текст
            if reply.text:
                question = reply.text
                if len(parts) > 1:
                    question = parts[1] + " " + reply.text
                history = ai_dialogs.get(chat_id, [])
                answer = await ai_chat(question, history)
                if answer:
                    await event.edit(f"📝 **Запрос:** {reply.text[:100]}\n\n🤖 **Ответ:**\n{answer}")
                    history.append({"role": "user", "content": question})
                    history.append({"role": "assistant", "content": answer})
                    ai_dialogs[chat_id] = history[-20:]
                else:
                    await event.edit("❌ Нейронка не ответила")
                return
            
            await event.edit("❌ Не могу распознать этот тип сообщения")
            return
    
    # Обычный запрос
    if len(parts) < 2:
        await event.edit("❌ Напиши: `.ai текст` или ответь на фото/видео")
        return
    
    question = parts[1].strip()
    await event.edit("🤖 Думаю...")
    
    try:
        history = ai_dialogs.get(chat_id, [])
        answer = await ai_chat(question, history)
        if answer:
            await event.edit(f"📝 **Запрос:** {question}\n\n🤖 **Ответ:**\n{answer}")
            history.append({"role": "user", "content": question})
            history.append({"role": "assistant", "content": answer})
            ai_dialogs[chat_id] = history[-20:]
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
        except:
            await event.edit("❌ В этом чате запрещено отправлять стикеры")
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
        else:
            await event.edit("❌ Не удалось конвертировать")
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
            await event.edit("❌ В ответе нет текста")
            return
        await event.edit("🔄 Перевожу...")
        try:
            translated = await translate_text(reply.text, "ru")
            if translated:
                await event.edit(f"🌍 **Перевод:**\n{translated}")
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
                await event.edit(f"🌍 **Перевод:**\n{translated}")
            else:
                await event.edit("❌ Не удалось перевести")
        except:
            await event.edit("❌ Ошибка перевода")
        return
    await event.edit("❌ Используй:\n• `.lang` (реплай)\n• `.lang en текст`")

@client.on(events.NewMessage(pattern=r'^\.calc|^\.калькулятор'))
async def calc_toggle(event):
    if not is_me(event):
        return
    text = event.message.text.strip().lower()
    parts = text.split()
    chat_id = event.chat_id
    if len(parts) == 1:
        status = calc_settings.get(chat_id, False)
        await event.edit(f"{'✅' if status else '❌'} Калькулятор {'включён' if status else 'выключен'}")
        return
    command = parts[1].strip().lower()
    if command in ['on', 'вкл']:
        calc_settings[chat_id] = True
        await event.edit("✅ Калькулятор включён")
    elif command in ['off', 'выкл']:
        calc_settings[chat_id] = False
        await event.edit("❌ Калькулятор выключен")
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
       
