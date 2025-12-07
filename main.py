import os
import json
import random
import asyncio
from datetime import datetime, timedelta
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import nest_asyncio

nest_asyncio.apply()  # لتجنب مشاكل EventLoop

# ----------------------------
BOT_TOKEN = "8539901233:AAFbs5MUXz8BIy0aqdijlzOHpLMGKeHZVf8"
ADMIN_ID = 7316706820  # ID الأدمن

# ----------------------------
# الملفات
USERS_FILE = "users.json"
CODES_VIP_FILE = "codes_vip.json"
CODES_NORMAL_FILE = "codes_normal.json"
CODES_DAILY_FILE = "codes_daily.json"

# ----------------------------
def load_json(file, default_type=dict):
    if os.path.exists(file):
        with open(file,"r") as f:
            data = json.load(f)
            if not isinstance(data, default_type):
                return default_type()
            return data
    return default_type()

def save_json(file, data):
    with open(file,"w") as f:
        json.dump(data, f)

users = load_json(USERS_FILE, dict)
codes_vip = load_json(CODES_VIP_FILE, list)
codes_normal = load_json(CODES_NORMAL_FILE, list)
codes_daily = load_json(CODES_DAILY_FILE, list)

VIP_USERS = {}
ALL_USERS = set()
LAST_MSG = {}

POINTS_PER_CODE = 5
VIP_DURATION_DAYS = 30

# ----------------------------
def save_all():
    save_json(USERS_FILE, users)
    save_json(CODES_VIP_FILE, codes_vip)
    save_json(CODES_NORMAL_FILE, codes_normal)
    save_json(CODES_DAILY_FILE, codes_daily)

# ----------------------------
def get_main_menu(uid):
    if str(uid) == str(ADMIN_ID):
        return ReplyKeyboardMarkup(
            [["🎁 كود جاهز","🗓️ أكواد اليوم"],
             ["⭐ VIP","📊 الإحصائيات"],
             ["🎯 نقاطي","🔧 إدارة الأدمن"]],
            resize_keyboard=True
        )
    else:
        return ReplyKeyboardMarkup(
            [["🎁 كود جاهز","🗓️ أكواد اليوم"],
             ["⭐ VIP","📊 الإحصائيات"],
             ["🎯 نقاطي"]],
            resize_keyboard=True
        )

code_buttons = ReplyKeyboardMarkup([["اخذ","كود تاني"],["🔙 رجوع"]], resize_keyboard=True)
VIP_BUTTONS = ReplyKeyboardMarkup([["💎 اشترك VIP"],["🔙 رجوع"]], resize_keyboard=True)
admin_menu = ReplyKeyboardMarkup(
    [["➕ إضافة كود VIP","➕ إضافة كود عادي","➕ إضافة كود اليوم"],
     ["عرض المستخدمين","عرض الأكواد"],
     ["⭐ ترقية VIP","📢 إرسال رسالة للجميع"],
     ["🔙 رجوع"]],
    resize_keyboard=True
)

# ----------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    ALL_USERS.add(uid)
    if uid not in users:
        users[uid] = {"add": False,"points":0,"daily_count":0,"last_day":str(datetime.now().date()),"username": update.effective_user.username or uid}
        save_all()
    else:
        users[uid]["username"] = update.effective_user.username or uid
    await update.message.reply_text("أهلاً بك! اختر من القائمة:", reply_markup=get_main_menu(uid))

# ----------------------------
def get_random_code_for_user(uid):
    if uid in VIP_USERS:
        available = codes_vip + codes_normal + codes_daily
    else:
        available = codes_normal + codes_daily
    return random.choice(available) if available else "❌ لا يوجد أكواد حالياً"

# ----------------------------
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    uid = str(update.effective_user.id)
    username = update.effective_user.username or uid
    ALL_USERS.add(uid)
    if uid not in users:
        users[uid] = {"add": False,"points":0,"daily_count":0,"last_day":str(datetime.now().date()),"username": username}
    else:
        users[uid]["username"] = username

    today = str(datetime.now().date())
    if users[uid].get("last_day") != today:
        users[uid]["daily_count"] = 0
        users[uid]["last_day"] = today

    import time
    now_time = time.time()
    last = LAST_MSG.get(uid,0)
    if now_time - last < 1:
        await update.message.reply_text("⚠️ سبام!")
        return
    LAST_MSG[uid] = now_time

    # زر الرجوع
    if text == "🔙 رجوع":
        await update.message.reply_text("🔙 تم الرجوع للقائمة الرئيسية:", reply_markup=get_main_menu(uid))
        users[uid]["last_code"] = ""
        users[uid]["wait_add_vip"] = False
        users[uid]["wait_add_normal"] = False
        users[uid]["wait_add_daily"] = False
        users[uid]["wait_upgrade_vip"] = False
        return

    # التعامل مع الأكواد
    if text == "كود تاني":
        await section_codes(update, context, uid)
        return
    if text == "اخذ":
        if "last_code" not in users[uid] or not users[uid]["last_code"]:
            await update.message.reply_text("❌ لم يتم تحديد كود بعد", reply_markup=get_main_menu(uid))
            return
        code = users[uid]["last_code"]
        users[uid]["points"] += POINTS_PER_CODE
        users[uid]["daily_count"] += 1
        await update.message.reply_text(
            f"🎁 كودك الكامل: {code}\n🎯 كسبت {POINTS_PER_CODE} نقطة في اللعبة\n💰 ادفع نص المال عشان تستخدم البوت",
            reply_markup=get_main_menu(uid)
        )
        users[uid]["last_code"] = ""
        save_all()
        return

    # الأقسام
    if text == "🎁 كود جاهز":
        await section_codes(update, context, uid)
    elif text == "🗓️ أكواد اليوم":
        await daily_codes(update, context, uid)
    elif text == "🎯 نقاطي":
        await show_points(update, context, uid)
    elif text == "📊 الإحصائيات":
        await show_stats(update, context, uid)
    elif text == "⭐ VIP":
        await vip_section(update, context, uid)
    elif text == "🔧 إدارة الأدمن":
        await admin_section(update, context, uid)
    else:
        if int(uid) == ADMIN_ID:
            await admin_handle(update, context, uid, text)
        else:
            await update.message.reply_text("اختر من القائمة 👇", reply_markup=get_main_menu(uid))

# ----------------------------
async def section_codes(update, context, uid):
    code = get_random_code_for_user(uid)
    users[uid]["last_code"] = code
    hidden_code = code[:3] + "***" if len(code) > 3 else "***"
    await update.message.reply_text(f"🎁 كود جزئي: {hidden_code}", reply_markup=code_buttons)

async def daily_codes(update, context, uid):
    today_codes = codes_daily[-5:] if codes_daily else []
    msg = "🗓️ أكواد اليوم:\n" + ("\n".join(today_codes) if today_codes else "❌ لا توجد أكواد اليوم")
    await update.message.reply_text(msg, reply_markup=get_main_menu(uid))

async def show_points(update, context, uid):
    await update.message.reply_text(f"🎯 نقاطك الحالية: {users[uid]['points']} نقطة", reply_markup=get_main_menu(uid))

async def show_stats(update, context, uid):
    total = len(ALL_USERS)
    vip_count = len(VIP_USERS)
    codes = len(codes_vip + codes_normal + codes_daily)
    await update.message.reply_text(
        f"📊 إحصائيات البوت:\n👥 عدد المستخدمين: {total}\n⭐ أعضاء VIP: {vip_count}\n🎁 عدد الأكواد: {codes}",
        reply_markup=get_main_menu(uid)
    )

async def vip_section(update, context, uid):
    if uid in VIP_USERS:
        end = datetime.fromtimestamp(VIP_USERS[uid]["end"])
        vip_codes = codes_vip[-5:] if codes_vip else []
        msg = f"✨ انت VIP لحد: {end}\n🎁 أكواد VIP:\n" + ("\n".join(vip_codes) if vip_codes else "❌ لا توجد أكواد VIP")
        await update.message.reply_text(msg, reply_markup=get_main_menu(uid))
    else:
        await update.message.reply_text("❌ مش VIP — اضغط الزر للتسجيل VIP:", reply_markup=VIP_BUTTONS)

# ----------------------------
async def admin_section(update, context, uid):
    if int(uid) != ADMIN_ID:
        await update.message.reply_text("❌ هذا القسم للأدمن فقط", reply_markup=get_main_menu(uid))
        return
    await update.message.reply_text("لوحة تحكم الأدمن:", reply_markup=admin_menu)

async def admin_handle(update, context, uid, text):
    if text == "➕ إضافة كود VIP":
        users[uid]["wait_add_vip"] = True
        await update.message.reply_text("✍️ أرسل الكود الجديد لـVIP:", reply_markup=ReplyKeyboardMarkup([["🔙 رجوع"]], resize_keyboard=True))
    elif text == "➕ إضافة كود عادي":
        users[uid]["wait_add_normal"] = True
        await update.message.reply_text("✍️ أرسل الكود الجديد للعادي:", reply_markup=ReplyKeyboardMarkup([["🔙 رجوع"]], resize_keyboard=True))
    elif text == "➕ إضافة كود اليوم":
        users[uid]["wait_add_daily"] = True
        await update.message.reply_text("✍️ أرسل الكود الجديد لليوم:", reply_markup=ReplyKeyboardMarkup([["🔙 رجوع"]], resize_keyboard=True))
    elif text == "⭐ ترقية VIP":
        users[uid]["wait_upgrade_vip"] = True
        await update.message.reply_text("✍️ أرسل اسم المستخدم لترقيته إلى VIP:", reply_markup=ReplyKeyboardMarkup([["🔙 رجوع"]], resize_keyboard=True))
    elif text in ["🔙 رجوع"]:
        await update.message.reply_text("🔙 تم الرجوع للقائمة الرئيسية:", reply_markup=admin_menu)
        users[uid]["wait_add_vip"] = False
        users[uid]["wait_add_normal"] = False
        users[uid]["wait_add_daily"] = False
        users[uid]["wait_upgrade_vip"] = False
    else:
        # استقبال الأكواد أو الترقيات
        if users[uid].get("wait_add_vip"):
            codes_vip.append(text)
            save_all()
            users[uid]["wait_add_vip"] = False
            await update.message.reply_text("✅ تم إضافة الكود VIP بنجاح", reply_markup=admin_menu)
        elif users[uid].get("wait_add_normal"):
            codes_normal.append(text)
            save_all()
            users[uid]["wait_add_normal"] = False
            await update.message.reply_text("✅ تم إضافة الكود العادي بنجاح", reply_markup=admin_menu)
        elif users[uid].get("wait_add_daily"):
            codes_daily.append(text)
            save_all()
            users[uid]["wait_add_daily"] = False
            await update.message.reply_text("✅ تم إضافة كود اليوم بنجاح", reply_markup=admin_menu)
        elif users[uid].get("wait_upgrade_vip"):
            # البحث عن المستخدم باليوزرنيم
            target_user = None
            for u_id, info in users.items():
                if str(text).lower() == str(info.get("username","")).lower():
                    target_user = u_id
                    break
            if target_user:
                VIP_USERS[target_user] = {"end": (datetime.now() + timedelta(days=VIP_DURATION_DAYS)).timestamp()}
                save_all()
                users[uid]["wait_upgrade_vip"] = False
                await update.message.reply_text(f"✅ تم ترقية @{text} إلى VIP لمدة {VIP_DURATION_DAYS} يوم", reply_markup=admin_menu)
            else:
                await update.message.reply_text("❌ لم أتمكن من العثور على المستخدم. تأكد من الاسم.", reply_markup=admin_menu)

# ----------------------------
# تشغيل البوت
app = Application.builder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT, handle))

asyncio.run(app.run_polling())