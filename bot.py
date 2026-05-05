import os
import json
import logging
import threading
import requests
from io import BytesIO
from datetime import datetime
from flask import Flask
from PIL import Image, ImageDraw, ImageFont
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ========== LOGGING ==========
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ========== CONFIGURATION ==========
BOT_TOKEN = "8747701984:AAEyKos8ZTnIswrUEHcCcI5jhZCTfsK-XgU"
OWNER_ID = 8345908621  # 🔴 YAHAN APNI ID DAL
DEVELOPER = "@Default_20009"

API_URL = "https://api.vectorxo.online/lookup"
API_KEY = "vectorxo"

PORT = int(os.environ.get("PORT", 8080))

# ========== FLASK HEALTH CHECK ==========
flask_app = Flask(__name__)

@flask_app.route('/')
def home():
    return "✅ NUMBER INFO BOT IS RUNNING!", 200

def run_flask():
    flask_app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False)

# ========== WELCOME IMAGE GENERATION ==========
def create_welcome_image(name, user_id, username):
    width, height = 800, 400
    img = Image.new("RGB", (width, height), (10, 20, 40))
    draw = ImageDraw.Draw(img)

    # Gradient background
    for i in range(height):
        r = 10 + int((i / height) * 30)
        g = 20 + int((i / height) * 60)
        b = 40 + int((i / height) * 100)
        draw.line([(0, i), (width, i)], fill=(r, g, b))

    # Accent lines
    draw.rectangle([(0, 0), (width, 5)], fill=(0, 180, 255))
    draw.rectangle([(0, height - 5), (width, height)], fill=(0, 180, 255))
    draw.rectangle([(0, 0), (8, height)], fill=(0, 180, 255))

    # Fonts
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        font_info = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except:
        font_title = ImageFont.load_default()
        font_info = ImageFont.load_default()

    # Title
    title = "🔍 NUMBER INFO BOT 🔍"
    tw = draw.textbbox((0, 0), title, font=font_title)[2]
    draw.text(((width - tw) // 2, 30), title, fill=(0, 200, 255), font=font_title)

    # User info
    draw.text((50, 100), "👤 USER INFO", fill=(100, 200, 255), font=font_info)
    draw.text((50, 135), f"Name: {name[:30]}", fill=(255, 255, 255), font=font_info)
    draw.text((50, 165), f"User ID: {user_id}", fill=(200, 200, 200), font=font_info)
    if username:
        draw.text((50, 195), f"Username: @{username}", fill=(200, 200, 200), font=font_info)

    # Footer
    fw = draw.textbbox((0, 0), f"⚡ Powered by {DEVELOPER}", font=font_info)[2]
    draw.text(((width - fw) // 2, height - 50), f"⚡ Powered by {DEVELOPER}", fill=(0, 180, 255), font=font_info)

    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)
    return bio

# ========== FETCH NUMBER DETAILS (Multi-Level) ==========
def fetch_number_details(mobile, visited=None, level=0):
    if visited is None:
        visited = set()
    if level > 2 or mobile in visited:
        return None
    visited.add(mobile)

    try:
        resp = requests.get(API_URL, params={"key": API_KEY, "mobile": mobile}, timeout=15)
        if resp.status_code != 200:
            return None
        data = resp.json()
        if not data:
            return None

        entry = data[0] if isinstance(data, list) else data
        alt = entry.get('alt')

        result = {
            "mobile": entry.get('mobile', mobile),
            "name": entry.get('name', 'N/A'),
            "father": entry.get('fname', 'N/A'),
            "address": entry.get('address', 'N/A').replace('!', ', '),
            "alternate": alt,
            "circle": entry.get('circle', 'N/A'),
            "id": entry.get('id', 'N/A'),
            "email": entry.get('email', 'N/A')
        }

        if alt and alt != 'N/A' and len(str(alt)) >= 10 and str(alt) != mobile:
            alt_details = fetch_number_details(str(alt), visited, level + 1)
            if alt_details:
                result["alternate_details"] = alt_details

        return result
    except Exception as e:
        print(f"[ERROR] {e}")
        return None

# ========== FORMAT OUTPUT (Simple Text) ==========
def format_details(details, indent=0):
    prefix = "  " * indent
    msg = f"{prefix}📱 Number: {details['mobile']}\n"
    msg += f"{prefix}👤 Name: {details['name']}\n"
    msg += f"{prefix}👨 Father: {details['father']}\n"
    msg += f"{prefix}📍 Address: {details['address'][:120]}\n"
    msg += f"{prefix}🔄 Alternate: {details['alternate']}\n"
    msg += f"{prefix}📡 Circle: {details['circle']}\n"
    msg += f"{prefix}🆔 ID: {details['id']}\n"
    msg += f"{prefix}📧 Email: {details['email']}\n"
    if 'alternate_details' in details:
        msg += f"{prefix}┌─ 🔄 ALTERNATE DETAILS ─┐\n"
        msg += format_details(details['alternate_details'], indent + 1)
        msg += f"{prefix}└────────────────────────┘\n"
    return msg

# ========== TELEGRAM BOT ==========
app = Application.builder().token(BOT_TOKEN).build()

# ========== START COMMAND ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    first_name = user.first_name or "User"
    username = user.username or ""

    # Notify owner about new user
    try:
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=f"🆕 *New User Started Bot!*\n\n👤 Name: {first_name}\n🆔 ID: `{user_id}`\n📛 Username: @{username if username else 'None'}\n⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            parse_mode="Markdown"
        )
    except:
        pass

    # Create welcome image
    img = create_welcome_image(first_name, user_id, username)
    
    await update.message.reply_photo(
        photo=img,
        caption=f"✅ *Welcome {first_name}!*\n\n🆔 Your ID: `{user_id}`\n\n📱 Send any phone number to get details.\n\n⚡ Powered by {DEVELOPER}",
        parse_mode="Markdown"
    )

# ========== NUMBER INFO HANDLER ==========
async def handle_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    # Extract digits only
    phone = ''.join(filter(str.isdigit, text))
    if len(phone) < 10:
        await update.message.reply_text("❌ *Invalid Number!*\n\nSend a valid 10-digit number.\nExample: `9876543210`", parse_mode="Markdown")
        return

    # Format to international
    if len(phone) == 10:
        phone = "91" + phone

    status_msg = await update.message.reply_text("🔍 *Searching...* Please wait.", parse_mode="Markdown")

    try:
        details = fetch_number_details(phone)
        if not details:
            await status_msg.edit_text(f"❌ *No information found* for `{phone}`\n\n⚡ Powered by {DEVELOPER}", parse_mode="Markdown")
            return

        output = f"📱 *NUMBER INFORMATION*\n\n"
        output += format_details(details)
        output += f"\n⚡ Powered by {DEVELOPER}"

        if len(output) > 4000:
            parts = [output[i:i+4000] for i in range(0, len(output), 4000)]
            for part in parts:
                await update.message.reply_text(part, parse_mode="Markdown")
            await status_msg.delete()
        else:
            await status_msg.edit_text(output, parse_mode="Markdown")
    except Exception as e:
        await status_msg.edit_text(f"❌ *Error:* {str(e)[:100]}\n\n⚡ Powered by {DEVELOPER}", parse_mode="Markdown")

# ========== REGISTER HANDLERS ==========
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_number))

# ========== MAIN ==========
if __name__ == "__main__":
    # Start Flask thread
    threading.Thread(target=run_flask, daemon=True).start()

    print("="*50)
    print("🔥 NUMBER INFO BOT STARTED!")
    print(f"👑 Owner ID: {OWNER_ID}")
    print(f"👨‍💻 Developer: {DEVELOPER}")
    print(f"✅ API URL: {API_URL}")
    print(f"🌐 Flask running on port {PORT}")
    print("="*50)

    app.run_polling()