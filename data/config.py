from environs import Env

# environs kutubxonasidan foydalanish
env = Env()
env.read_env()

# .env fayl ichidan quyidagilarni o'qiymiz
BOT_TOKEN = env.str("BOT_TOKEN")  # Bot Token
ADMINS = env.list("ADMINS")  # adminlar ro'yxati


DB_USER = env.str("DB_USER", default="")
DB_PASS = env.str("DB_PASS", default="")
DB_NAME = env.str("DB_NAME", default="")
DB_HOST = env.str("DB_HOST", default="")
