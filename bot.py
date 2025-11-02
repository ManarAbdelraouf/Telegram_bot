# bot.py
import telebot
import time
import json
import os
from threading import Thread
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, BotCommand
from datetime import datetime, timedelta

# ---------------- الإعداد ----------------
TOKEN = "8204513171:AAEGMFx4AqnIrtjLlmbl3i4KDZ9JWrojDCQ"  # ← استبدلي بالتوكن الخاص بكِ
bot = telebot.TeleBot(TOKEN)

bot.delete_my_commands()

DATA_FILE = "data.json"

# ---------------- تحميل/حفظ البيانات ----------------
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        return {"groups": {}, "schedules": {}, "next_schedule_id": 1}
def save_data(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

data = load_data()
GROUPS = data.get("groups", {})

# ---------------- تسجيل الجروبات تلقائيًا ----------------
@bot.message_handler(func=lambda m: m.chat.type in ["group","supergroup"])
def auto_register_group(msg):
    chat = msg.chat
    chat_id = str(chat.id)
    if chat_id not in GROUPS:
        GROUPS[chat_id] = chat.title
        data["groups"] = GROUPS
        save_data(data)
        print(f"✅ تم تسجيل الجروب تلقائيًا: {chat.title} | {chat_id}")

# ---------------- أدوات مساعدة ----------------
def parse_time_hhmm(s):
    try:
        parts = s.strip().split(":")
        if len(parts) != 2:
            return None
        h = int(parts[0])
        m = int(parts[1])
        if 0 <= h < 24 and 0 <= m < 60:
            return (h, m)
    except:
        return None
    return None

def weekday_name(num):
    names = {1: "الإثنين",2:"الثلاثاء",3:"الأربعاء",4:"الخميس",5:"الجمعة",6:"السبت",7:"الأحد"}
    return names.get(num, str(num))

def get_egypt_time():
    return datetime.utcnow() + timedelta(hours=2)  # توقيت مصر

# ---------------- إنشاء الرسائل المجدولة ----------------
def create_schedule(user_id, text, time_str, repeat, groups, weekdays):
    sid = str(data.get("next_schedule_id",1))
    entry = {
        "user_id": user_id,
        "groups": groups,
        "text": text,
        "time": time_str,
        "repeat": repeat,
        "weekdays": weekdays
    }
    data["schedules"][sid] = entry
    data["next_schedule_id"] = int(sid)+1
    save_data(data)
    return sid

# ---------------- أوامر البوت ----------------
@bot.message_handler(commands=['start'])
def cmd_start(msg):
    bot.send_message(msg.chat.id,
        "مرحبًا بكم.\n\n"
        "أوامر متاحة:\n"
        "/schedule — لبدء جدولة رسالة جديدة.\n"
        "/my_schedules — لعرض جداولك الحالية.\n"
        "/إلغاء_<المعرف> — لإلغاء جدول بواسطة رقم المعرف. مثال: /إلغاء_2\n"
        "\nملاحظة: يجب أن يكون البوت أدمنًا في المجموعات المسجلة حتى يتمكن من الإرسال."
    )

@bot.message_handler(commands=['schedule'])
def cmd_schedule(msg):
    bot.reply_to(msg, "الرجاء كتابة نص الرسالة:")
    bot.register_next_step_handler(msg, handle_text_step)

def handle_text_step(msg):
    text = msg.text
    if not text:
        bot.reply_to(msg, "لم أستلم نصًا صالحًا.")
        return
    user_id = str(msg.chat.id)
    tmp_key = f"tmp_{user_id}"
    data[tmp_key] = {"partial":{"text": text}, "selected":[]}
    save_data(data)
    bot.reply_to(msg, "الرجاء إدخال الوقت بصيغة HH:MM (مثال: 09:30):")
    bot.register_next_step_handler(msg, handle_time_step)

def handle_time_step(msg):
    user_id = str(msg.chat.id)
    tmp_key = f"tmp_{user_id}"
    t = msg.text
    parsed = parse_time_hhmm(t)
    if not parsed:
        bot.reply_to(msg,"صيغة الوقت غير صحيحة. حاول مجددًا HH:MM")
        # إعادة تسجيل الـ handler لتجربة ثانية
        bot.register_next_step_handler(msg, handle_time_step)
        return
    data[tmp_key]["partial"]["time"] = t
    save_data(data)

    if not GROUPS:
        bot.reply_to(msg,"لا توجد مجموعات مسجلة. أضف البوت كأدمن أولاً.")
        del data[tmp_key]
        save_data(data)
        return

    # المتابعة لاختيار المجموعات
    markup = InlineKeyboardMarkup(row_width=1)
    for gid, name in GROUPS.items():
        markup.add(InlineKeyboardButton(name, callback_data=f"sel_{gid}"))
    markup.add(InlineKeyboardButton("تأكيد اختيار المجموعات", callback_data="confirm_groups"))
    bot.send_message(user_id, "اختر/اخترِ المجموعات:", reply_markup=markup)

# ---------------- اختيار المجموعات ----------------
@bot.callback_query_handler(func=lambda c: c.data.startswith("sel_") or c.data=="confirm_groups")
def callback_select_group(call):
    user_id = str(call.message.chat.id)
    tmp_key = f"tmp_{user_id}"
    if tmp_key not in data: return
    selected = data[tmp_key]["selected"]
    if call.data.startswith("sel_"):
        gid = call.data.split("_",1)[1]
        if gid in selected: selected.remove(gid)
        else: selected.append(gid)
        data[tmp_key]["selected"] = selected
        save_data(data)
        bot.answer_callback_query(call.id,"تم التحديث")
    elif call.data=="confirm_groups":
        if not selected:
            bot.answer_callback_query(call.id,"اختر مجموعة واحدة على الأقل")
            return
        markup = InlineKeyboardMarkup(row_width=4)
        days_buttons = [
            InlineKeyboardButton("الإثنين", callback_data="day_1"),
            InlineKeyboardButton("الثلاثاء", callback_data="day_2"),
            InlineKeyboardButton("الأربعاء", callback_data="day_3"),
            InlineKeyboardButton("الخميس", callback_data="day_4"),
            InlineKeyboardButton("الجمعة", callback_data="day_5"),
            InlineKeyboardButton("السبت", callback_data="day_6"),
            InlineKeyboardButton("الأحد", callback_data="day_7"),
            InlineKeyboardButton("كل يوم", callback_data="repeat_daily"),
            InlineKeyboardButton("تأكيد الاختيار", callback_data="confirm_days")
        ]
        markup.add(*days_buttons)
        bot.edit_message_text("اختر الأيام أو كل يوم:", chat_id=user_id, message_id=call.message.message_id, reply_markup=markup)

# ---------------- اختيار الأيام ----------------
@bot.callback_query_handler(func=lambda c: c.data.startswith("day_") or c.data in ["confirm_days","repeat_daily"])
def callback_select_days(call):
    user_id = str(call.message.chat.id)
    tmp_key = f"tmp_{user_id}"
    if tmp_key not in data: return

    if "selected_days" not in data[tmp_key]:
        data[tmp_key]["selected_days"] = []

    selected_days = data[tmp_key]["selected_days"]

    if call.data.startswith("day_"):
        d = int(call.data.split("_")[1])
        if d in selected_days:
            selected_days.remove(d)
            bot.answer_callback_query(call.id, f"تم إلغاء: {weekday_name(d)}")
        else:
            selected_days.append(d)
            bot.answer_callback_query(call.id, f"تم اختيار: {weekday_name(d)}")
        data[tmp_key]["selected_days"] = selected_days
        save_data(data)
    elif call.data=="repeat_daily":
        partial = data[tmp_key]["partial"]
        selected_groups = data[tmp_key]["selected"]
        create_schedule(user_id, partial["text"], partial["time"], "daily", selected_groups, [])
        bot.edit_message_text(f"تم إنشاء الجدول اليومي الساعة {partial['time']}", chat_id=user_id, message_id=call.message.message_id)
        del data[tmp_key]; save_data(data)
    elif call.data=="confirm_days":
        if not data[tmp_key]["selected_days"]:
            bot.answer_callback_query(call.id, "اختر يومًا واحدًا على الأقل")
            return
        partial = data[tmp_key]["partial"]
        selected_groups = data[tmp_key]["selected"]
        create_schedule(user_id, partial["text"], partial["time"], "weekly", selected_groups, data[tmp_key]["selected_days"])
        bot.edit_message_text("تم إنشاء الجدول الأسبوعي بنجاح!", chat_id=user_id, message_id=call.message.message_id)
        del data[tmp_key]; save_data(data)

# ---------------- عرض الجداول ----------------
@bot.message_handler(commands=['my_schedules'])
def cmd_my_schedules(msg):
    uid = str(msg.chat.id)
    schedules = data.get("schedules",{})
    lines = []
    for sid,s in schedules.items():
        if str(s["user_id"])==uid:
            gnames = ", ".join(GROUPS.get(g,g) for g in s["groups"])
            rep = "يومي" if s["repeat"]=="daily" else "أسبوعي: "+", ".join(weekday_name(n) for n in s.get("weekdays",[]))
            lines.append(f"ID:{sid} | {rep} | {s['time']}\nالمجموعات:{gnames}\nالنص:{s['text']}")
    if not lines: bot.reply_to(msg,"لا توجد جداول")
    else: bot.reply_to(msg,"\n\n".join(lines))

# ---------------- إلغاء جدول ----------------
@bot.message_handler(regexp=r"^/إلغاء_\d+$")
def cmd_cancel(msg):
    sid = str(msg.text.split("_")[1])
    schedules = data.get("schedules", {})
    
    # التحقق من وجود الجدول
    if sid in schedules:
        # التحقق إن الجدول يخص المستخدم نفسه
        if str(schedules[sid]["user_id"]) != str(msg.chat.id):
            bot.reply_to(msg,"لا يمكنك إلغاء جدول لا تملكه")
            return
        
        # حذف الجدول من البيانات وحفظها
        del schedules[sid]
        data["schedules"] = schedules
        save_data(data)
        bot.reply_to(msg,f"✅ تم إلغاء الجدول {sid} نهائيًا من البيانات")
    else:
        bot.reply_to(msg,"⚠️ المعرف غير موجود")

# ---------------- وظيفة الإرسال التلقائي ----------------
def check_schedules():
    while True:
        now = get_egypt_time()
        schedules = data.get("schedules",{})
        for sid,s in schedules.items():
            h,m = map(int, s["time"].split(":"))
            send_today = False
            if s["repeat"]=="daily":
                send_today = (now.hour==h and now.minute==m)
            elif s["repeat"]=="weekly":
                if now.isoweekday() in s["weekdays"] and now.hour==h and now.minute==m:
                    send_today = True
            if send_today:
                for gid in s["groups"]:
                    try:
                        bot.send_message(gid, s["text"])
                        print(f"تم إرسال الرسالة إلى {gid} | {s['text']}")
                    except Exception as e:
                        print(f"خطأ عند الإرسال إلى {gid}: {e}")
        time.sleep(60)

Thread(target=check_schedules).start()

# ---------------- تشغيل البوت ----------------
def run_bot():
    print("✅ تم تشغيل البوت")
    bot.infinity_polling()

Thread(target=run_bot).start()
