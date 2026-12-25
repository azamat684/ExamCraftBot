from aiogram import Router, F, types
from aiogram.fsm.context import FSMContext
from .encoding_links import decode_id, encode_id
from states.test import ChatStates

router = Router()

@router.callback_query(F.data.startswith("reply_"))
async def start_reply(callback: types.CallbackQuery, state: FSMContext):
    encoded_sender_id = callback.data.split("_")[1]
    sender_id = decode_id(encoded_sender_id)
    
    await state.update_data(sending_to=sender_id)
    await state.set_state(ChatStates.writing_message)
    
    await callback.message.answer("✍️ Write your reply. It will be sent anonymously to the sender:")
    await callback.answer()

# @router.callback_query(F.data.startswith("who_"))
# async def who_is_this(callback: types.CallbackQuery):
#     # Standard anonymous bot logic: 
#     # Don't give away the ID, but maybe give a hint or a funny message.
#     await callback.answer(
#         "🕵️ It's a secret! This user prefers to remain anonymous.", 
#         show_alert=True
#     )