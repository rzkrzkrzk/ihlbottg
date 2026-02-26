import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')

# Настройки лиги
LEAGUE_NAME = "Инновационная Хоккейная Лига (IHL)"
LEAGUE_CHANNEL = "@ihlpuck"  # Канал с новостями

# Время напоминания (в минутах до матча)
REMINDER_MINUTES = 30

# Настройки админки (будут храниться в БД)
DEFAULT_ADMIN_LOGIN = "rzkihl"
DEFAULT_ADMIN_PASSWORD = "ihl123"