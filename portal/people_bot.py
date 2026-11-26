#!/usr/bin/env python3
"""Telegram character constructor: ordinary people via our Grok image API."""
import os, time
from pathlib import Path
import aiohttp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes

TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "")
ALLOWED_CHAT = os.environ.get("TG_ALLOWED_CHAT", "")
XAI_API_KEY = os.environ.get("XAI_API_KEY", "")
XAI_MODEL = os.environ.get("XAI_IMAGE_MODEL", "grok-imagine-image")
OUT_DIR = Path(os.environ.get("PEOPLE_BOT_OUT", "/opt/people-bot/out"))

OPTIONS = {
    "gender": [("female", "Девушка"), ("male", "Парень"), ("couple", "Пара")],
    "age": [("18-25", "18–25 лет"), ("26-35", "26–35 лет"), ("36-50", "36–50 лет"), ("50+", "50+ лет")],
    "hair": [("dark", "Тёмные волосы"), ("light", "Светлые волосы"), ("brown", "Русые/каштановые"), ("short", "Короткая стрижка")],
    "outfit": [("casual", "Обычная одежда"), ("sport", "Спортивная одежда"), ("business", "Повседневный business"), ("summer", "Летняя одежда")],
    "place": [("street", "Городская улица"), ("home", "Квартира"), ("cafe", "Кафе"), ("nature", "Природа"), ("office", "Офис")],
    "pose": [("portrait", "Портрет"), ("full", "В полный рост"), ("sitting", "Сидит естественно")],
    "photo": [("modern", "Современное фото"), ("old", "Старое фото"), ("film", "Плёнка"), ("polaroid", "Polaroid")],
    "variation": [("natural", "Натурально"), ("distinctive", "Больше вариативности"), ("candid", "Случайный момент")],
    "theme": [("american", "Современные США"), ("europe", "Современная Европа"), ("urban", "Современный мегаполис"), ("suburban", "Современный пригород")],
    "aspect": [("1:1", "1:1"), ("3:4", "3:4"), ("9:16", "9:16")],
}
DEFAULTS = {"gender":"female", "age":"26-35", "hair":"brown", "outfit":"casual", "place":"street", "pose":"portrait", "photo":"modern", "variation":"natural", "theme":"american", "aspect":"3:4"}


def allowed(update):
    return not ALLOWED_CHAT or str(update.effective_chat.id) == ALLOWED_CHAT


def label(kind, value):
    return dict(OPTIONS[kind]).get(value, value)


def state(context):
    return context.user_data.setdefault("character", DEFAULTS.copy())


def keyboard(context):
    s = state(context); rows = []
    for kind in ("gender", "age", "hair", "outfit", "place", "pose", "photo", "variation", "theme", "aspect"):
        buttons = [InlineKeyboardButton(("✅ " if s[kind] == v else "") + text, callback_data=f"set:{kind}:{v}") for v, text in OPTIONS[kind]]
        rows.append(buttons)
    rows.append([InlineKeyboardButton("🎨 Создать персонажа", callback_data="generate")])
    return InlineKeyboardMarkup(rows)


def summary(context):
    s = state(context)
    return (f"👤 {label('gender',s['gender'])}, {label('age',s['age'])}\n"
            f"💇 {label('hair',s['hair'])}\n👕 {label('outfit',s['outfit'])}\n"
            f"📍 {label('place',s['place'])}\n🧍 {label('pose',s['pose'])}\n📷 {label('photo',s['photo'])}\n✨ {label('variation',s['variation'])}\n🇺🇸 {label('theme',s['theme'])}\n📐 {s['aspect']}")


def prompt(context):
    s = state(context)
    gender = {"female":"woman", "male":"man", "couple":"couple"}[s["gender"]]
    hair = {"dark":"dark hair", "light":"light hair", "brown":"brown hair", "short":"short haircut"}[s["hair"]]
    outfit = {"casual":"ordinary casual clothes", "sport":"sportswear", "business":"smart casual clothes", "summer":"summer clothes"}[s["outfit"]]
    place = {"street":"an American city street", "home":"an American apartment", "cafe":"an American cafe", "nature":"an American rural landscape", "office":"an American office"}[s["place"]]
    pose = {"portrait":"a natural portrait", "full":"a full-body photo", "sitting":"sitting naturally"}[s["pose"]]
    theme = {"american":"modern everyday American life", "europe":"modern everyday European life", "urban":"a contemporary Western European or American metropolis", "suburban":"a modern American or European suburb"}[s["theme"]]
    photo_styles = {"modern":"modern smartphone photo", "old":"an authentic old family photograph with faded colors and slight grain", "film":"35mm analog film photo with natural grain", "polaroid":"vintage Polaroid instant photo with soft colors"}
    variation = {"natural":"natural variation", "distinctive":"strongly varied face, hair and clothing details", "candid":"an unexpected candid moment and composition"}
    return (f"A realistic candid photograph of an ordinary {gender}, age {s['age']}, in {theme}, "
            f"with {hair}, wearing {outfit}, {place}, {pose}. "
            f"Photo style: {photo_styles[s['photo']]}. Variation: {variation[s['variation']]}. "
            "Natural face, realistic skin texture, everyday person, imperfect details, documentary photography, "
            "natural lighting, no text, no logo, no watermark, not a fashion model. "
            "Modern Western visual language, contemporary 2020s styling, no Soviet or post-Soviet aesthetics, no Eastern Bloc styling, no communist-era clothing or interiors. "
            "Vary facial features, hair details, clothing colors, lighting and background composition each time.")


async def generate_image(context):
    s = state(context)
    payload = {"model": XAI_MODEL, "prompt": prompt(context), "n": 1, "response_format": "url", "aspect_ratio": s["aspect"]}
    headers = {"Authorization": f"Bearer {XAI_API_KEY}", "Content-Type": "application/json"}
    timeout = aiohttp.ClientTimeout(total=180)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post("https://api.x.ai/v1/images/generations", json=payload, headers=headers) as r:
            body = await r.text()
            if r.status >= 300: raise RuntimeError(f"Grok HTTP {r.status}: {body[:300]}")
            data = await r.json()
        url = data.get("data", [{}])[0].get("url")
        if not url: raise RuntimeError("Grok не вернул изображение")
        async with session.get(url) as image:
            image.raise_for_status(); return await image.read()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    context.user_data.clear(); state(context)
    await update.message.reply_text("🎨 Конструктор персонажа\n\nВыбери параметры:", reply_markup=keyboard(context))
    await update.message.reply_text(summary(context))


async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if not allowed(update): return
    if q.data == "generate":
        if context.user_data.get("busy"): return
        context.user_data["busy"] = True
        try:
            await q.message.reply_text("⏳ Создаю персонажа через наш Grok...")
            data = await generate_image(context)
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            path = OUT_DIR / f"character_{int(time.time())}.jpg"; path.write_bytes(data)
            with path.open("rb") as f: await q.message.reply_photo(f, caption=summary(context))
        except Exception as e: await q.message.reply_text(f"❌ {e}")
        finally: context.user_data["busy"] = False
        return
    try:
        _, kind, value = q.data.split(":", 2)
        if kind in OPTIONS and value in dict(OPTIONS[kind]): state(context)[kind] = value
        await q.edit_message_text(summary(context), reply_markup=keyboard(context))
    except Exception: await q.message.reply_text("Нажми /start и выбери параметры заново.")


def main():
    if not TG_BOT_TOKEN: raise SystemExit("Set TG_BOT_TOKEN")
    if not XAI_API_KEY: raise SystemExit("Set XAI_API_KEY")
    app = ApplicationBuilder().token(TG_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__": main()
