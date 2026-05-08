import os
import asyncio
import logging
from telethon import TelegramClient, events, Button, functions, types
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PasswordHashInvalidError, FloodWaitError

API_ID = 27699293
API_HASH = '2f0aa06fe4f782c5ebd5454c19774c79'
BOT_TOKEN = '8147851766:AAEyZJpvH5f2dPg53CSq65dQs0dUIkmJKas'

try:
    API_ID = int(API_ID)
except ValueError:
    print("Error: API_ID must be an integer.")
    exit(1)

# Configure logging
logging.basicConfig(format='[%(levelname) 5s/%(asctime)s] %(name)s: %(message)s', level=logging.WARNING)

# Bot Client
bot = TelegramClient('bot_session', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# User states and dynamic clients
user_data = {}

# Bengali Strings
STRINGS = {
    'start': (
        "👋 **এই বট দিয়ে তুমি নিজের Telegram একাউন্ট লগইন করে নিচের কাজগুলো করতে পারবে:**\n\n"
        "• **All Group Leave**\n"
        "• **All Channel Leave**\n"
        "• **All Chats Delete**\n"
        "• **Logout**\n\n"
        "👇 **নিচের বাটন থেকে শুরু করো:**"
    ),
    'login_btn': "🔐 Login",
    'logout_btn': "🚪 Logout",
    'ask_phone': "📱 **তোমার নাম্বার দাও (উদাহরণ: +8801XXXXXXXXX):**",
    'ask_otp': "✅ **কোড পাঠানো হয়েছে! এখন কোডটি পাঠাও (যেমন: 12345)**",
    'ask_2fa': "🔐 **তোমার একাউন্টে 2-Step Verification পাসওয়ার্ড সেট করা আছে। দয়া করে সেটা দাও:**",
    'login_success': "✅ **লগইন সম্পন্ন হয়েছে!**\n\n👇 **কাজ বেছে নাও:**",
    'leave_groups_btn': "🚫 Leave All Groups",
    'leave_channels_btn': "📺 Leave All Chann...",
    'delete_chats_btn': "🗑️ Delete All Chats",
    'remove_all_btn': "🔥 Everything Remove",
    'working_groups': "⌛ **সব গ্রুপ ছাড়ার কাজ চলছে...**",
    'working_channels': "⌛ **সব চ্যানেল ছাড়ার কাজ চলছে...**",
    'working_chats': "⌛ **সব চ্যাট মুছে ফেলা হচ্ছে...**",
    'logged_out': "🚪 **লগআউট সম্পন্ন হয়েছে! ✅**",
    'session_expired': "⚠️ **সেশন পাওয়া যায়নি। /start লিখে আবার শুরু করো।**"
}

# --- Shared UI ---

def get_main_buttons():
    return [
        [Button.inline(STRINGS['login_btn'], data='login'), Button.inline(STRINGS['logout_btn'], data='logout')]
    ]

def get_dashboard_buttons():
    return [
        [Button.inline(STRINGS['leave_groups_btn'], data='leave_groups'), 
         Button.inline(STRINGS['leave_channels_btn'], data='leave_channels')],
        [Button.inline(STRINGS['delete_chats_btn'], data='delete_chats'),
         Button.inline(STRINGS['remove_all_btn'], data='remove_all')],
        [Button.inline(STRINGS['logout_btn'], data='logout')]
    ]

# --- Handlers ---

@bot.on(events.NewMessage(pattern='/start'))
async def start_handler(event):
    await event.respond(STRINGS['start'], buttons=get_main_buttons())

@bot.on(events.NewMessage())
async def message_handler(event):
    user_id = event.sender_id
    if user_id not in user_data:
        return

    state = user_data[user_id].get('state')
    text = event.text.strip()

    if state == 'WAITING_FOR_PHONE':
        phone = text
        client = TelegramClient(f'sessions/{user_id}', API_ID, API_HASH)
        await client.connect()
        
        try:
            code_hash = await client.send_code_request(phone)
            user_data[user_id].update({
                'state': 'WAITING_FOR_OTP',
                'phone': phone,
                'hash': code_hash.phone_code_hash,
                'client': client
            })
            await event.respond(STRINGS['ask_otp'])
        except Exception as e:
            await event.respond(f"❌ **Error:** `{str(e)}`\n\nTry /start again.")
            user_data.pop(user_id, None)

    elif state == 'WAITING_FOR_OTP':
        otp = text.replace(' ', '')
        client = user_data[user_id]['client']
        phone = user_data[user_id]['phone']
        phone_hash = user_data[user_id]['hash']

        try:
            await client.sign_in(phone, otp, phone_code_hash=phone_hash)
            await show_dashboard(event, user_id)
        except SessionPasswordNeededError:
            user_data[user_id]['state'] = 'WAITING_FOR_2FA'
            await event.respond(STRINGS['ask_2fa'])
        except PhoneCodeInvalidError:
            await event.respond("❌ **ভুল কোড। আবার চেষ্টা করো:**")
        except Exception as e:
            await event.respond(f"❌ **Error:** `{str(e)}`")

    elif state == 'WAITING_FOR_2FA':
        password = text
        client = user_data[user_id]['client']
        try:
            await client.sign_in(password=password)
            await show_dashboard(event, user_id)
        except PasswordHashInvalidError:
            await event.respond("❌ **ভুল পাসওয়ার্ড। আবার চেষ্টা করো:**")
        except Exception as e:
            await event.respond(f"❌ **Error:** `{str(e)}`")

async def show_dashboard(event, user_id):
    user_data[user_id]['state'] = 'LOGGED_IN'
    await event.respond(STRINGS['login_success'], buttons=get_dashboard_buttons())

# --- Actions ---

async def run_leave_groups(client, event):
    count = 0
    msg = await event.respond(STRINGS['working_groups'])
    async for dialog in client.iter_dialogs():
        if dialog.is_group:
            try:
                await client(functions.channels.LeaveChannelRequest(dialog.entity))
                count += 1
                if count % 5 == 0:
                    await msg.edit(f"⏳ **{count} টি গ্রুপ ছাড়া হয়েছে...**")
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds)
            except Exception:
                continue
    await msg.edit(f"✅ **{count} টি গ্রুপ ছেড়ে দেওয়া হয়েছে।**")

async def run_leave_channels(client, event):
    count = 0
    msg = await event.respond(STRINGS['working_channels'])
    async for dialog in client.iter_dialogs():
        if dialog.is_channel and not dialog.is_group:
            try:
                await client(functions.channels.LeaveChannelRequest(dialog.entity))
                count += 1
                if count % 5 == 0:
                    await msg.edit(f"⏳ **{count} টি চ্যানেল ছাড়া হয়েছে...**")
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds)
            except Exception:
                continue
    await msg.edit(f"✅ **{count} টি চ্যানেল ছেড়ে দেওয়া হয়েছে।**")

async def run_delete_chats(client, event):
    count = 0
    msg = await event.respond(STRINGS['working_chats'])
    async for dialog in client.iter_dialogs():
        # Clean up everything except the bot conversation itself if possible
        try:
            await client(functions.messages.DeleteHistoryRequest(
                peer=dialog.entity,
                max_id=0,
                just_clear=False,
                revoke=True
            ))
            count += 1
            if count % 5 == 0:
                await msg.edit(f"⏳ **{count} টি চ্যাট ডিলিট হয়েছে...**")
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
        except Exception:
            continue
    await msg.edit(f"✅ **{count} টি চ্যাট ডিলিট হয়েছে।**")

@bot.on(events.CallbackQuery())
async def callback_handler(event):
    user_id = event.sender_id
    data = event.data.decode()

    if data == 'login':
        user_data[user_id] = {'state': 'WAITING_FOR_PHONE'}
        await event.edit(STRINGS['ask_phone'])
        return

    if data == 'logout':
        if user_id in user_data and 'client' in user_data[user_id]:
            client = user_data[user_id]['client']
            try:
                if client.is_connected():
                    await client.log_out()
            except: pass
            
            # Local cleanup
            user_data.pop(user_id, None)
            session_path = f'sessions/{user_id}.session'
            if os.path.exists(session_path):
                try: os.remove(session_path)
                except: pass
        
        await event.edit(STRINGS['logged_out'], buttons=[Button.inline(STRINGS['login_btn'], data='login')])
        return

    # Check if logged in for other actions
    if user_id not in user_data or 'client' not in user_data[user_id]:
        await event.answer(STRINGS['session_expired'], alert=True)
        return

    client = user_data[user_id]['client']
    if not await client.is_user_authorized():
        await event.answer("⚠️ আপনার সেশন এক্সপায়ার হয়েছে। আবার লগইন করুন।", alert=True)
        return

    if data == 'leave_groups':
        await run_leave_groups(client, event)
    elif data == 'leave_channels':
        await run_leave_channels(client, event)
    elif data == 'delete_chats':
        await run_delete_chats(client, event)
    elif data == 'remove_all':
        await run_leave_groups(client, event)
        await run_leave_channels(client, event)
        await run_delete_chats(client, event)
        await event.respond("✨ **সব কিছু সাকসেসফুলি রিমুভ করা হয়েছে!**")

# Ensure sessions directory exists
if not os.path.exists('sessions'):
    os.makedirs('sessions')

print("Bot is starting...")
bot.run_until_disconnected()
