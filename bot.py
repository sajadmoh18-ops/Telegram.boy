import logging
import os
import asyncio
import time
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from file_converter import convert_to_pdf, images_to_pdf, compress_pdf

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("BOT_TOKEN", "8715590354:AAEtfxKZ_nbeDKGApup3deLF0Pxs69gPOlg")
STATS_FILE = "bot_stats.json"

# --- Stats Management ---
def load_stats():
    if os.path.exists(STATS_FILE):
        with open(STATS_FILE, 'r') as f:
            return json.load(f)
    return {"total_users": [], "total_files": 0}

def save_stats(stats):
    with open(STATS_FILE, 'w') as f:
        json.dump(stats, f)

def update_user_stats(user_id):
    stats = load_stats()
    if user_id not in stats["total_users"]:
        stats["total_users"].append(user_id)
    stats["total_files"] += 1
    save_stats(stats)

# --- Helpers ---
def get_file_size_mb(file_path):
    if os.path.exists(file_path):
        return round(os.path.getsize(file_path) / (1024 * 1024), 2)
    return 0

def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("ℹ️ عن البوت", callback_data="about"), InlineKeyboardButton("📊 إحصائياتي", callback_data="my_stats")],
        [InlineKeyboardButton("🛠 الأنواع المدعومة", callback_data="formats"), InlineKeyboardButton("❓ مساعدة", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

# --- Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    welcome_text = (
        f"🌟 **أهلاً بك {user.first_name} في النسخة المطورة!** 🌟\n\n"
        "أنا مساعدك الذكي لتحويل الملفات إلى PDF بأعلى جودة وضغط مثالي. 🚀\n\n"
        "✨ **ما يميزني:**\n"
        "• تحويل فوري لجميع ملفات Office 📁\n"
        "• دمج ذكي للصور تلقائياً 🖼\n"
        "• ضغط الملفات للحفاظ على الحجم 📉\n"
        "• سرعة فائقة ودقة متناهية ⚡️\n\n"
        "👇 **ابدأ الآن بإرسال أي ملف أو صورة!**"
    )
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(), parse_mode="Markdown")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    
    if query.data == "about":
        text = "🤖 **عن البوت:**\nتم تطوير هذا البوت لتقديم تجربة تحويل ملفات سلسة واحترافية باستخدام تقنيات LibreOffice المتقدمة."
    elif query.data == "my_stats":
        stats = load_stats()
        text = f"📊 **إحصائيات النظام:**\n• عدد المستخدمين: {len(stats['total_users'])}\n• الملفات المحولة: {stats['total_files']}"
    elif query.data == "formats":
        text = "🛠 **الأنواع المدعومة:**\n• Word (.docx, .doc)\n• Excel (.xlsx, .xls)\n• PowerPoint (.pptx, .ppt)\n• الصور (JPG, PNG, WebP)"
    elif query.data == "help":
        text = "❓ **كيفية الاستخدام:**\nفقط أرسل الملف أو الصور. للصور، انتظر 4 ثوانٍ بعد آخر صورة وسأقوم بدمجها تلقائياً."
    
    await query.edit_message_text(text, reply_markup=get_main_keyboard(), parse_mode="Markdown")

async def process_images(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    await asyncio.sleep(4)
    user_data = context.application.user_data.get(chat_id)
    if not user_data or "photo_paths" not in user_data or not user_data["photo_paths"]: return
    
    status_msg = await context.bot.send_message(chat_id, "⚙️ **جاري دمج الصور... 🖼**", parse_mode="Markdown")
    photo_paths = user_data["photo_paths"]
    user_data["photo_paths"] = []
    output_pdf_path = f"merged_{chat_id}.pdf"
    
    try:
        path, duration = images_to_pdf(photo_paths, output_pdf_path)
        if path:
            await status_msg.edit_text("📉 **جاري تحسين الضغط...**", parse_mode="Markdown")
            compressed_path = compress_pdf(path, f"final_{output_pdf_path}")
            size_mb = get_file_size_mb(compressed_path)
            
            await context.bot.send_document(
                chat_id=chat_id,
                document=open(compressed_path, 'rb'),
                caption=f"✅ **تم الدمج والتحويل بنجاح!**\n\n📊 **الحجم:** {size_mb} MB\n⏱ **الوقت:** {duration} ثانية",
                parse_mode="Markdown"
            )
            update_user_stats(chat_id)
            await status_msg.delete()
            if os.path.exists(path): os.remove(path)
            if os.path.exists(compressed_path): os.remove(compressed_path)
    except Exception as e:
        await status_msg.edit_text("⚠️ **عذراً، حدث خطأ أثناء الدمج.**")
    finally:
        for p in photo_paths:
            if os.path.exists(p): os.remove(p)

async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    
    # Handle Photos
    if update.message.photo:
        if "photo_paths" not in context.user_data: context.user_data["photo_paths"] = []
        file = await update.message.photo[-1].get_file()
        path = f"./{file.file_id}.jpg"
        await file.download_to_drive(path)
        context.user_data["photo_paths"].append(path)
        if "image_task" in context.user_data: context.user_data["image_task"].cancel()
        context.user_data["image_task"] = asyncio.create_task(process_images(chat_id, context))
        return

    # Handle Documents
    if update.message.document:
        doc = update.message.document
        name = doc.file_name
        supported = ('.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.jpg', '.png', '.jpeg', '.webp')
        
        if not name.lower().endswith(supported):
            await update.message.reply_text("❌ **هذا الملف غير مدعوم.** يرجى إرسال ملفات Office أو صور.", parse_mode="Markdown")
            return

        status_msg = await update.message.reply_text("📥 **جاري استلام الملف...**", parse_mode="Markdown")
        file = await context.bot.get_file(doc.file_id)
        input_path = f"./{name}"
        await file.download_to_drive(input_path)
        orig_size = get_file_size_mb(input_path)
        
        # If it's an image sent as document, treat it like a photo for merging
        if name.lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
            if "photo_paths" not in context.user_data: context.user_data["photo_paths"] = []
            context.user_data["photo_paths"].append(input_path)
            await status_msg.delete()
            if "image_task" in context.user_data: context.user_data["image_task"].cancel()
            context.user_data["image_task"] = asyncio.create_task(process_images(chat_id, context))
            return

        await status_msg.edit_text("⚙️ **جاري التحويل الاحترافي... ⏳**", parse_mode="Markdown")
        output_path = f"{os.path.splitext(name)[0]}.pdf"
        
        path, duration = convert_to_pdf(input_path, output_path)
        
        if path:
            await status_msg.edit_text("📉 **جاري ضغط الملف وتحسينه...**", parse_mode="Markdown")
            compressed_path = compress_pdf(path, f"comp_{output_path}")
            final_size = get_file_size_mb(compressed_path)
            
            await update.message.reply_document(
                document=open(compressed_path, 'rb'),
                caption=(
                    f"✅ **تم التحويل بنجاح!**\n\n"
                    f"📏 **الحجم الأصلي:** {orig_size} MB\n"
                    f"📉 **الحجم الجديد:** {final_size} MB\n"
                    f"⏱ **وقت المعالجة:** {duration} ثانية"
                ),
                parse_mode="Markdown"
            )
            update_user_stats(chat_id)
            await status_msg.delete()
            if os.path.exists(path): os.remove(path)
            if os.path.exists(compressed_path): os.remove(compressed_path)
        else:
            await status_msg.edit_text("⚠️ **حدث خطأ أثناء التحويل. تأكد من أن الملف غير محمي بكلمة سر.**")
        
        if os.path.exists(input_path): os.remove(input_path)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 **عذراً، أنا أتعامل مع الملفات والصور فقط!**\n\n"
        "يرجى إرسال ملف (Word, Excel, PPT) أو صور لتحويلها إلى PDF فوراً.",
        parse_mode="Markdown",
        reply_markup=get_main_keyboard()
    )

def main() -> None:
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, handle_media))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling()

if __name__ == "__main__":
    main()
