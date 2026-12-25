import asyncio
import logging
import os
import time

from aiogram import Router, types, F
from aiogram.enums import ParseMode
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from data.config import ADMINS
from filters.admin import IsBotAdminFilter
from loader import db
from states.test import AdminState
from utils.pgtoexcel import export_to_excel

router = Router()
logger = logging.getLogger(__name__)


# --- KEYBOARDS ---
def get_admin_dashboard() -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Users (Excel)", callback_data="admin_all_users")
    builder.button(text="📢 Send Reklama", callback_data="admin_start_reklama")
    builder.button(text="📈 Stats", callback_data="admin_stats")
    builder.button(text="🧹 Clean Database", callback_data="admin_ask_clean")
    builder.adjust(2, 2)
    return builder.as_markup()


def get_cancel_keyboard(callback_data: str = "admin_cancel") -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Cancel", callback_data=callback_data)
    return builder.as_markup()


# --- ENTRY POINT ---
@router.message(Command("#admin"), IsBotAdminFilter(ADMINS))
async def admin_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🛠 <b>Admin Control Panel</b>\nChoose an action:",
        reply_markup=get_admin_dashboard(),
        parse_mode=ParseMode.HTML,
    )


# --- CANCEL / BACK TO DASHBOARD ---
@router.callback_query(F.data == "admin_cancel", IsBotAdminFilter(ADMINS))
async def cancel_admin_action(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text(
        "🛠 <b>Admin Control Panel</b>\nAction canceled. Choose an action:",
        reply_markup=get_admin_dashboard(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer("Canceled")


# --- ALL USERS (EXCEL EXPORT) ---
@router.callback_query(F.data == "admin_all_users", IsBotAdminFilter(ADMINS))
async def get_all_users_callback(call: types.CallbackQuery):
    await call.answer("Preparing Excel file...")

    users = await db.select_all_users()
    os.makedirs("data", exist_ok=True)
    file_path = "data/users_list.xlsx"

    try:
        await export_to_excel(
            data=users,
            headings=["ID", "Full Name", "Username", "Telegram ID"],
            filepath=file_path,
        )
        await call.message.answer_document(
            document=types.FSInputFile(file_path),
            caption=f"📊 Total exported users: <b>{len(users)}</b>",
            parse_mode=ParseMode.HTML,
        )
    except Exception as error:
        logger.error(f"Excel export failed: {error}")
        await call.message.answer(
            "❌ Failed to export users. Check logs for details.",
            parse_mode=ParseMode.HTML,
        )


# --- REKLAMA (BROADCAST) ---
@router.callback_query(F.data == "admin_start_reklama", IsBotAdminFilter(ADMINS))
async def ask_reklama_step(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AdminState.ask_ad_content)
    await call.message.edit_text(
        "📩 <b>Send the post</b> you want to broadcast (text, photo, video, etc.):",
        reply_markup=get_cancel_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer()


@router.message(AdminState.ask_ad_content, IsBotAdminFilter(ADMINS))
async def broadcast_reklama(message: types.Message, state: FSMContext):
    await state.clear()
    users = await db.select_all_users()
    total = len(users)

    if total == 0:
        return await message.answer(
            "⚠️ No users found in the database.",
            reply_markup=get_admin_dashboard(),
        )

    sent = 0
    blocked = 0
    failed = 0
    status_msg = await message.answer(
        f"⏳ Broadcasting to <b>{total}</b> users...",
        parse_mode=ParseMode.HTML,
    )

    for index, user in enumerate(users, start=1):
        # Change to user["telegram_id"] if your db returns dicts/asyncpg Records
        user_id = user[-1]
        try:
            await message.send_copy(chat_id=user_id)
            sent += 1
        except TelegramRetryAfter as e:
            # Respect Telegram's flood limit and retry once
            await asyncio.sleep(e.retry_after)
            try:
                await message.send_copy(chat_id=user_id)
                sent += 1
            except Exception:
                failed += 1
        except TelegramForbiddenError:
            blocked += 1
        except Exception as error:
            failed += 1
            logger.info(f"Failed to send reklama to {user_id}: {error}")

        # Update progress every 25 users
        if index % 25 == 0 and index < total:
            try:
                await status_msg.edit_text(
                    f"⏳ Broadcasting... <b>{index}/{total}</b>\n"
                    f"✅ Sent: {sent} | 🚫 Blocked: {blocked} | ❌ Failed: {failed}",
                    parse_mode=ParseMode.HTML,
                )
            except TelegramBadRequest:
                pass

        await asyncio.sleep(0.05)

    await status_msg.edit_text(
        f"✅ <b>Broadcast Finished!</b>\n\n"
        f"• Sent: <b>{sent}</b>\n"
        f"• Blocked bot: <b>{blocked}</b>\n"
        f"• Failed: <b>{failed}</b>\n"
        f"• Total: <b>{total}</b>",
        reply_markup=get_admin_dashboard(),
        parse_mode=ParseMode.HTML,
    )


# --- CLEAN DATABASE ---
@router.callback_query(F.data == "admin_ask_clean", IsBotAdminFilter(ADMINS))
async def confirm_clean_db(call: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Yes, Delete All", callback_data="admin_confirm_delete")
    builder.button(text="❌ Cancel", callback_data="admin_cancel")
    builder.adjust(2)

    await call.message.edit_text(
        "⚠️ <b>DANGER ZONE</b>\n"
        "Are you sure you want to wipe <b>all users</b> from the database? "
        "This cannot be undone.",
        reply_markup=builder.as_markup(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer()


@router.callback_query(F.data == "admin_confirm_delete", IsBotAdminFilter(ADMINS))
async def execute_clean_db(call: types.CallbackQuery):
    await db.delete_users()
    await call.message.edit_text(
        "🗑 <b>Baza muvaffaqiyatli tozalandi!</b>",
        reply_markup=get_admin_dashboard(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer("Database cleared")


# --- STATS ---
@router.callback_query(F.data == "admin_stats", IsBotAdminFilter(ADMINS))
async def show_stats(call: types.CallbackQuery):
    stats = await db.get_stats()

    text = (
        "📈 <b>Global Bot Statistics</b>\n\n"
        f"👤 <b>Total Users:</b> <code>{stats['total']}</code>\n"
        f"🟢 <b>Active in Last 24h:</b> <code>{stats['active_24h']}</code>\n"
        f"💬 <b>Messages in Last 24h:</b> <code>{stats['messages_24h']}</code>\n"
        f"🕒 <b>Server Time:</b> <code>{time.strftime('%H:%M:%S')}</code>\n\n"
        "Keep growing! 🚀"
    )

    try:
        await call.message.edit_text(
            text,
            reply_markup=get_admin_dashboard(),
            parse_mode=ParseMode.HTML,
        )
    except TelegramBadRequest:
        # Happens if the button is tapped twice within the same second
        pass
    await call.answer()


def get_admin_dashboard() -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Users (Excel)", callback_data="admin_all_users")
    builder.button(text="📢 Send Reklama", callback_data="admin_start_reklama")
    builder.button(text="🔍 Find User", callback_data="admin_find_user")
    builder.button(text="📈 Stats", callback_data="admin_stats")
    builder.button(text="🧹 Clean Database", callback_data="admin_ask_clean")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

import html

# --- HELPER: User Profile Card & Action Buttons ---
def build_user_card(user) -> tuple[str, types.InlineKeyboardMarkup]:
    uid = user["telegram_id"]
    full_name = html.escape(user["full_name"] or "Unknown")
    username = f"@{user['username']}" if user["username"] else "None"
    is_banned = bool(user.get("is_banned", False)) if isinstance(user, dict) else bool(user["is_banned"])
    status_text = "🚫 <b>Banned</b>" if is_banned else "🟢 <b>Active</b>"

    text = (
        f"👤 <b>User Profile</b>\n\n"
        f"• <b>Name:</b> <a href=\"tg://user?id={uid}\">{full_name}</a>\n"
        f"• <b>Username:</b> {username}\n"
        f"• <b>Telegram ID:</b> <code>{uid}</code>\n"
        f"• <b>Status:</b> {status_text}"
    )

    builder = InlineKeyboardBuilder()
    if is_banned:
        builder.button(text="✅ Unban", callback_data=f"admin_unban_{uid}")
    else:
        builder.button(text="🚫 Ban", callback_data=f"admin_ban_{uid}")

    builder.button(text="✉️ Send Message", callback_data=f"admin_msg_{uid}")
    builder.button(text="⬅️ Back", callback_data="admin_cancel")
    builder.adjust(2, 1)
    return text, builder.as_markup()


# --- FIND USER ---
@router.callback_query(F.data == "admin_find_user", IsBotAdminFilter(ADMINS))
async def ask_find_user(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AdminState.find_user)
    await call.message.edit_text(
        "🔍 <b>Find User</b>\nSend the user's <code>Telegram ID</code> or <code>@username</code>:",
        reply_markup=get_cancel_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer()


@router.message(AdminState.find_user, IsBotAdminFilter(ADMINS))
async def process_find_user(message: types.Message, state: FSMContext):
    query = (message.text or "").strip()
    user = await db.find_user(query)

    if not user:
        return await message.answer(
            "❌ User not found. Try another <code>Telegram ID</code> or <code>@username</code>:",
            reply_markup=get_cancel_keyboard(),
            parse_mode=ParseMode.HTML,
        )

    await state.clear()
    text, kb = build_user_card(user)
    await message.answer(text, reply_markup=kb, parse_mode=ParseMode.HTML)


# --- BAN / UNBAN ---
@router.callback_query(F.data.startswith("admin_ban_"), IsBotAdminFilter(ADMINS))
async def ban_user_callback(call: types.CallbackQuery):
    uid = int(call.data.removeprefix("admin_ban_"))
    await db.set_ban_status(uid, True)
    user = await db.find_user(str(uid))

    if user:
        text, kb = build_user_card(user)
        await call.message.edit_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)
    await call.answer("🚫 User banned!", show_alert=True)


@router.callback_query(F.data.startswith("admin_unban_"), IsBotAdminFilter(ADMINS))
async def unban_user_callback(call: types.CallbackQuery):
    uid = int(call.data.removeprefix("admin_unban_"))
    await db.set_ban_status(uid, False)
    user = await db.find_user(str(uid))

    if user:
        text, kb = build_user_card(user)
        await call.message.edit_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)
    await call.answer("✅ User unbanned!", show_alert=True)


# --- DIRECT MESSAGE TO USER ---
@router.callback_query(F.data.startswith("admin_msg_"), IsBotAdminFilter(ADMINS))
async def ask_admin_dm(call: types.CallbackQuery, state: FSMContext):
    uid = int(call.data.removeprefix("admin_msg_"))
    await state.update_data(target_user_id=uid)
    await state.set_state(AdminState.message_user)
    await call.message.edit_text(
        f"✉️ <b>Send message to</b> <code>{uid}</code>\n"
        "Type your message (text, photo, voice, etc.):",
        reply_markup=get_cancel_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await call.answer()


@router.message(AdminState.message_user, IsBotAdminFilter(ADMINS))
async def send_admin_dm(message: types.Message, state: FSMContext):
    data = await state.get_data()
    uid = data.get("target_user_id")
    await state.clear()

    if not uid:
        return await message.answer("⚠️ Target user lost. Please search again.", reply_markup=get_admin_dashboard())

    try:
        await message.send_copy(chat_id=uid)
        await message.answer(
            f"✅ Message delivered to <code>{uid}</code>!",
            reply_markup=get_admin_dashboard(),
            parse_mode=ParseMode.HTML,
        )
    except TelegramForbiddenError:
        await message.answer(
            f"❌ Could not send: user <code>{uid}</code> has blocked the bot.",
            reply_markup=get_admin_dashboard(),
            parse_mode=ParseMode.HTML,
        )
    except Exception as error:
        logger.error(f"Admin DM failed to {uid}: {error}")
        await message.answer(
            "❌ Failed to send message.",
            reply_markup=get_admin_dashboard(),
        )