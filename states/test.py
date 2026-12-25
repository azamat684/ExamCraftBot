from aiogram.filters.state import StatesGroup, State



class AdminState(StatesGroup):
    are_you_sure = State()
    ask_ad_content = State()


class ChatStates(StatesGroup):
    writing_message = State()

class AdminState(StatesGroup):
    ask_ad_content = State()
    find_user = State()
    message_user = State()