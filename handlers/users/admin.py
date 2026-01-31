import logging
import asyncio
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder
import time
from loader import db, bot
from states.test import AdminState
from filters.admin import IsBotAdminFilter
from data.config import ADMINS
from utils.pgtoexcel import export_to_excel

router = Router()

# Helper to create the dashboard
def get_admin_dashboard():
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="📊 All Users (Excel)", callback_data="admin_all_users"), 
                types.InlineKeyboardButton(text="📢 Send Reklama", callback_data="admin_start_reklama"))
    builder.row(types.InlineKeyboardButton(text="🧹 Clean Database", callback_data="admin_ask_clean"),
                types.InlineKeyboardButton(text="Stats", callback_data="admin_stats"))
    return builder.as_markup()

# --- ENTRY POINT ---
@router.message(Command('.admin'), IsBotAdminFilter(ADMINS))
async def admin_menu(message: types.Message):
    await message.answer("🛠 **Admin Control Panel**\nChoose an action:", reply_markup=get_admin_dashboard())

# --- ALL USERS LOGIC ---
@router.callback_query(F.data == "admin_all_users", IsBotAdminFilter(ADMINS))
async def get_all_users_callback(call: types.CallbackQuery):
    await call.answer("Preparing Excel file...")
    users = await db.select_all_users()
    file_path = f"data/users_list.xlsx"
    
    await export_to_excel(data=users, headings=['ID', 'Full Name', 'Username', 'Telegram ID'], filepath=file_path)
    await call.message.answer_document(types.FSInputFile(file_path))

# --- REKLAMA LOGIC ---
@router.callback_query(F.data == "admin_start_reklama", IsBotAdminFilter(ADMINS))
async def ask_reklama_step(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AdminState.ask_ad_content)
    await call.message.edit_text("📩 **Send the post** you want to broadcast (text, photo, etc.):")
    await call.answer()

@router.message(AdminState.ask_ad_content, IsBotAdminFilter(ADMINS))
async def broadcast_reklama(message: types.Message, state: FSMContext):
    users = await db.select_all_users()
    count = 0
    status_msg = await message.answer(f"⏳ Broadcasting to {len(users)} users...")
    
    for user in users:
        user_id = user[-1] # Assuming Telegram ID is the last column
        try:
            await message.send_copy(chat_id=user_id)
            count += 1
            await asyncio.sleep(0.05)
        except Exception as error:
            logging.info(f"Failed to send to {user_id}: {error}")
    
    await status_msg.edit_text(f"✅ Reklama finished!\nSent to: {count} users.")
    await state.clear()

# --- CLEAN DB LOGIC ---
@router.callback_query(F.data == "admin_ask_clean", IsBotAdminFilter(ADMINS))
async def confirm_clean_db(call: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.row(
        types.InlineKeyboardButton(text="✅ Yes, Delete Everything", callback_data="admin_confirm_delete"),
        types.InlineKeyboardButton(text="❌ No, Cancel", callback_data="admin_cancel")
    )
    await call.message.edit_text("⚠️ **DANGER ZONE**\nAre you sure you want to wipe the database?", reply_markup=builder.as_markup())

@router.callback_query(F.data == "admin_confirm_delete", IsBotAdminFilter(ADMINS))
async def execute_clean_db(call: types.CallbackQuery):
    await db.delete_users()
    await call.message.edit_text("🗑 Baza muvaffaqiyatli tozalandi!")
    await call.answer()

@router.callback_query(F.data == "admin_cancel", IsBotAdminFilter(ADMINS))
async def cancel_admin_action(call: types.CallbackQuery):
    await call.message.edit_text("Amal bekor qilindi.")
    await call.answer()


@router.callback_query(F.data == "admin_stats", IsBotAdminFilter(ADMINS))
async def show_stats(call: types.CallbackQuery):
    stats = await db.get_stats()
    
    text = (
        "📈 **Global Bot Statistics**\n\n"
        f"👤 **Total Users:** `{stats['total']}`\n"
        f"🟢 **Active in Last 24h:** `{stats['active_24h']}`\n"
        f"💬 **Messages in Last 24h:** `{stats['messages_24h']}`\n"
        f"🕒 **Server Time:** `{time.strftime('%H:%M:%S')}`\n\n"
        "Keep growing! 🚀"
    )
    
    await call.message.edit_text(text, reply_markup=get_admin_dashboard(), parse_mode="Markdown")
    await call.answer()