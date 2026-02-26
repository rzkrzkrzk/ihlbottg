import logging
import asyncio
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ConversationHandler
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

from config import BOT_TOKEN
from database import Database
from keyboards import main_menu_keyboard, teams_keyboard, schedule_keyboard, subscriptions_keyboard
from notifications import NotificationService
from admin import *

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Инициализация базы данных
db = Database()

# ===== Обработчики команд и callback =====

async def start(update: Update, context):
    """Обработчик команды /start"""
    user = update.effective_user
    
    # Регистрируем пользователя
    db.register_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name
    )
    
    welcome_text = (
        f"🏒 *Добро пожаловать в бота {user.first_name}!*\n\n"
        f"⚡️ *Инновационная Хоккейная Лига (IHL)*\n\n"
        f"Здесь вы можете:\n"
        f"• 📅 Посмотреть расписание матчей\n"
        f"• 🏒 Узнать информацию о командах\n"
        f"• 🔔 Подписаться на уведомления о матчах любимых команд\n\n"
        f"Выберите действие в меню ниже:"
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=main_menu_keyboard(),
        parse_mode='Markdown'
    )

async def button_callback(update: Update, context):
    """Обработчик нажатий на inline кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == "back_to_main":
        await query.edit_message_text(
            "Главное меню:",
            reply_markup=main_menu_keyboard()
        )
    
    elif query.data == "schedule":
        await show_schedule_menu(query)
    
    elif query.data == "schedule_today":
        await show_today_schedule(query)
    
    elif query.data == "schedule_week":
        await show_week_schedule(query)
    
    elif query.data == "teams":
        await show_teams_list(query)
    
    elif query.data.startswith("team_"):
        team_id = int(query.data.replace("team_", ""))
        await show_team_info(query, team_id, user_id)
    
    elif query.data.startswith("subscribe_"):
        team_id = int(query.data.replace("subscribe_", ""))
        await subscribe_to_team(query, team_id, user_id)
    
    elif query.data.startswith("unsubscribe_"):
        team_id = int(query.data.replace("unsubscribe_", ""))
        await unsubscribe_from_team(query, team_id, user_id)
    
    elif query.data.startswith("team_matches_"):
        team_id = int(query.data.replace("team_matches_", ""))
        await show_team_matches(query, team_id)
    
    elif query.data == "my_subscriptions":
        await show_my_subscriptions(query, user_id)
    
    elif query.data == "about":
        await show_about(query)

async def show_schedule_menu(query):
    """Показать меню расписания"""
    await query.edit_message_text(
        "📅 *Расписание матчей*\n\n"
        "Выберите период:",
        reply_markup=schedule_keyboard(),
        parse_mode='Markdown'
    )

async def show_today_schedule(query):
    """Показать расписание на сегодня"""
    matches = db.get_todays_matches()
    
    if not matches:
        await query.edit_message_text(
            "📅 На сегодня матчей нет.",
            reply_markup=schedule_keyboard()
        )
        return
    
    text = "📅 *Матчи на сегодня:*\n\n"
    for match in matches:
        text += f"🏒 *{match['home_name']}* — *{match['away_name']}*\n"
        text += f"⏰ {match['match_time']}\n"
        text += f"📍 {match['home_city']}\n\n"
    
    await query.edit_message_text(
        text,
        reply_markup=schedule_keyboard(),
        parse_mode='Markdown'
    )

async def show_week_schedule(query):
    """Показать расписание на неделю"""
    matches = db.get_upcoming_matches(7)
    
    if not matches:
        await query.edit_message_text(
            "📅 На ближайшую неделю матчей нет.",
            reply_markup=schedule_keyboard()
        )
        return
    
    text = "📅 *Матчи на ближайшую неделю:*\n\n"
    current_date = None
    
    for match in matches:
        if match['match_date'] != current_date:
            current_date = match['match_date']
            text += f"\n*{current_date}:*\n"
        
        text += f"🏒 {match['home_name']} — {match['away_name']} в {match['match_time']}\n"
    
    await query.edit_message_text(
        text,
        reply_markup=schedule_keyboard(),
        parse_mode='Markdown'
    )

async def show_teams_list(query):
    """Показать список команд"""
    await query.edit_message_text(
        "🏒 *Команды Инновационной Хоккейной Лиги*\n\n"
        "Выберите команду для просмотра информации:",
        reply_markup=teams_keyboard(),
        parse_mode='Markdown'
    )

async def show_team_info(query, team_id, user_id):
    """Показать информацию о команде"""
    team = db.get_team(team_id)
    if not team:
        await query.edit_message_text("Команда не найдена")
        return
    
    # Проверяем, подписан ли пользователь
    subscriptions = db.get_user_subscriptions(user_id)
    is_subscribed = any(t['id'] == team_id for t in subscriptions)
    
    text = (
        f"🏒 *{team['name']}*\n"
        f"📍 Город: {team['city']}\n"
    )
    
    if team.get('short_name'):
        text += f"📝 Сокращение: {team['short_name']}\n"
    
    if team.get('achievements'):
        text += f"🏆 Достижения: {team['achievements']}\n"
    
    from keyboards import team_actions_keyboard
    await query.edit_message_text(
        text,
        reply_markup=team_actions_keyboard(team_id, is_subscribed),
        parse_mode='Markdown'
    )

async def show_team_matches(query, team_id):
    """Показать матчи команды"""
    team = db.get_team(team_id)
    matches = db.get_matches_for_team(team_id)
    
    if not matches:
        await query.edit_message_text(
            f"У команды *{team['name']}* нет ближайших матчей.",
            reply_markup=teams_keyboard(),
            parse_mode='Markdown'
        )
        return
    
    text = f"📅 *Ближайшие матчи {team['name']}:*\n\n"
    
    for match in matches:
        if match['home_team_id'] == team_id:
            text += f"🏒 *{team['name']}* — {match['away_name']}\n"
        else:
            text += f"🏒 {match['home_name']} — *{team['name']}*\n"
        
        text += f"📅 {match['match_date']} в {match['match_time']}\n"
        text += f"📍 {match['home_city'] if match['home_team_id'] == team_id else match['away_city']}\n\n"
    
    from keyboards import back_keyboard
    await query.edit_message_text(
        text,
        reply_markup=back_keyboard(),
        parse_mode='Markdown'
    )

async def subscribe_to_team(query, team_id, user_id):
    """Подписка на команду"""
    team = db.get_team(team_id)
    
    if db.subscribe_user(user_id, team_id):
        text = f"✅ Вы подписались на уведомления о матчах *{team['name']}*!\n\nТеперь вы будете получать напоминания за 30 минут до каждого матча."
    else:
        text = f"❌ Не удалось подписаться. Возможно, вы уже подписаны на эту команду."
    
    # Обновляем клавиатуру
    subscriptions = db.get_user_subscriptions(user_id)
    is_subscribed = any(t['id'] == team_id for t in subscriptions)
    
    from keyboards import team_actions_keyboard
    await query.edit_message_text(
        text,
        reply_markup=team_actions_keyboard(team_id, is_subscribed),
        parse_mode='Markdown'
    )

async def unsubscribe_from_team(query, team_id, user_id):
    """Отписка от команды"""
    team = db.get_team(team_id)
    
    if db.unsubscribe_user(user_id, team_id):
        text = f"✅ Вы отписались от уведомлений о матчах *{team['name']}*."
    else:
        text = f"❌ Не удалось отписаться."
    
    # Обновляем клавиатуру
    subscriptions = db.get_user_subscriptions(user_id)
    is_subscribed = any(t['id'] == team_id for t in subscriptions)
    
    from keyboards import team_actions_keyboard
    await query.edit_message_text(
        text,
        reply_markup=team_actions_keyboard(team_id, is_subscribed),
        parse_mode='Markdown'
    )

async def show_my_subscriptions(query, user_id):
    """Показать подписки пользователя"""
    await query.edit_message_text(
        "🔔 *Ваши подписки*\n\n"
        "Здесь отображаются команды, на которые вы подписаны:",
        reply_markup=subscriptions_keyboard(user_id),
        parse_mode='Markdown'
    )

async def show_about(query):
    """Показать информацию о боте"""
    text = (
        "ℹ️ *О боте*\n\n"
        "Это официальный бот *Инновационной Хоккейной Лиги (IHL)*\n\n"
        "🤖 *Возможности:*\n"
        "• Просмотр расписания матчей\n"
        "• Информация о командах\n"
        "• Уведомления о матчах\n\n"
        "📢 *Новости лиги:* @ihlpuck\n\n"
        "⚡️ *Версия:* 1.0.0"
    )
    
    from keyboards import back_keyboard
    await query.edit_message_text(
        text,
        reply_markup=back_keyboard(),
        parse_mode='Markdown'
    )

async def error_handler(update: Update, context):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}")

async def post_init(application: Application):
    """Действия после инициализации бота"""
    # Создаем планировщик для уведомлений
    scheduler = AsyncIOScheduler(timezone=pytz.timezone('Europe/Moscow'))
    
    # Создаем сервис уведомлений
    notification_service = NotificationService(application.bot)
    
    # Проверяем уведомления каждую минуту
    scheduler.add_job(
        notification_service.check_and_send_reminders,
        trigger=CronTrigger(minute='*'),  # Каждую минуту
        args=[application],
        id='match_reminders'
    )
    
    scheduler.start()
    logger.info("Планировщик уведомлений запущен")

def main():
    """Главная функция"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    
    # Добавляем обработчики команд
    application.add_handler(CommandHandler("start", start))
    
    # Админка - вход
    admin_login_handler = ConversationHandler(
        entry_points=[CommandHandler("adminkaihl", admin_login_start)],
        states={
            ADMIN_LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_login_handler)],
            ADMIN_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_password_handler)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    application.add_handler(admin_login_handler)
    
    # Добавление матча
    add_match_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_match_home_handler, pattern="^admin_add_match$")],
        states={
            ADD_MATCH_HOME: [CallbackQueryHandler(add_match_home_handler, pattern="^admin_home_")],
            ADD_MATCH_AWAY: [CallbackQueryHandler(add_match_away_handler, pattern="^admin_away_")],
            ADD_MATCH_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_match_date_handler)],
            ADD_MATCH_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_match_time_handler)],
        },
        fallbacks=[CallbackQueryHandler(cancel_operation, pattern="^back_to_admin$")],
    )
    application.add_handler(add_match_handler)
    
    # Редактирование команд
    edit_team_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(edit_team_handler, pattern="^admin_edit_team_")],
        states={
            EDIT_TEAM_FIELD: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_team_field_handler)],
            EDIT_TEAM_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_team_value_handler)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    application.add_handler(edit_team_handler)
    
    # Рассылка сообщений
    broadcast_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_broadcast, pattern="^admin_broadcast$")],
        states={
            BROADCAST_MESSAGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, broadcast_message_handler)],
        },
        fallbacks=[CallbackQueryHandler(cancel_operation, pattern="^back_to_admin$")],
    )
    application.add_handler(broadcast_handler)
    
    # Смена логина/пароля
    change_credentials_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(change_credentials_menu, pattern="^admin_change_credentials$")],
        states={
            CHANGE_LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, change_login_handler)],
            CHANGE_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, change_password_handler)],
        },
        fallbacks=[CallbackQueryHandler(cancel_operation, pattern="^back_to_admin$")],
    )
    application.add_handler(change_credentials_handler)
    
    # Обработчик callback-запросов для админки
    application.add_handler(CallbackQueryHandler(admin_panel_callback, pattern="^admin_"))
    
    # Основной обработчик callback-запросов
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()