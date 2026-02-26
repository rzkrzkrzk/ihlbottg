import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from database import Database
from keyboards import (
    admin_main_keyboard, admin_teams_keyboard, admin_matches_keyboard,
    back_to_admin_keyboard
)

logger = logging.getLogger(__name__)
db = Database()

# Состояния для ConversationHandler
(ADMIN_LOGIN, ADMIN_PASSWORD, 
 ADD_MATCH_HOME, ADD_MATCH_AWAY, ADD_MATCH_DATE, ADD_MATCH_TIME,
 BROADCAST_MESSAGE,
 CHANGE_LOGIN, CHANGE_PASSWORD, CONFIRM_CHANGE,
 EDIT_TEAM_SELECT, EDIT_TEAM_FIELD, EDIT_TEAM_VALUE) = range(11)

# Временное хранилище данных
admin_sessions = {}  # user_id -> {'authenticated': bool}
temp_match_data = {}  # user_id -> dict
temp_broadcast = {}  # user_id -> {'message': str}
temp_credentials = {}  # user_id -> dict
temp_team_edit = {}  # user_id -> {'team_id': int, 'field': str}

async def admin_login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало процесса входа в админку"""
    user_id = update.effective_user.id
    
    # Сбрасываем сессию
    admin_sessions[user_id] = {'authenticated': False}
    
    await update.message.reply_text(
        "🔐 *Вход в панель администратора*\n\n"
        "Введите логин:",
        parse_mode='Markdown'
    )
    
    return ADMIN_LOGIN

async def admin_login_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода логина"""
    user_id = update.effective_user.id
    login = update.message.text
    
    # Сохраняем логин во временные данные
    if user_id not in admin_sessions:
        admin_sessions[user_id] = {}
    admin_sessions[user_id]['login'] = login
    
    await update.message.reply_text("Введите пароль:")
    
    return ADMIN_PASSWORD

async def admin_password_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода пароля"""
    user_id = update.effective_user.id
    password = update.message.text
    login = admin_sessions.get(user_id, {}).get('login', '')
    
    # Проверяем логин и пароль
    if db.check_admin_credentials(login, password):
        admin_sessions[user_id]['authenticated'] = True
        
        await update.message.reply_text(
            "✅ *Вход выполнен успешно!*\n\n"
            "Добро пожаловать в панель администратора.",
            reply_markup=admin_main_keyboard(),
            parse_mode='Markdown'
        )
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            "❌ *Неверный логин или пароль!*\n\n"
            "Попробуйте снова. /adminkaihl",
            parse_mode='Markdown'
        )
        return ConversationHandler.END

async def admin_panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback-запросов в админ-панели"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # Проверяем аутентификацию
    if not admin_sessions.get(user_id, {}).get('authenticated', False):
        await query.edit_message_text(
            "❌ Сессия истекла. Войдите снова через /adminkaihl"
        )
        return
    
    if query.data == "back_to_admin":
        await query.edit_message_text(
            "🔐 *Панель администратора*\n\nВыберите действие:",
            reply_markup=admin_main_keyboard(),
            parse_mode='Markdown'
        )
    
    elif query.data == "admin_add_match":
        await start_add_match(query, context)
    
    elif query.data == "admin_list_matches":
        await list_matches(query, context)
    
    elif query.data == "admin_edit_teams":
        await edit_teams_menu(query, context)
    
    elif query.data == "admin_broadcast":
        await start_broadcast(query, context)
    
    elif query.data == "admin_change_credentials":
        await change_credentials_menu(query, context)
    
    elif query.data.startswith("admin_delete_match_"):
        match_id = int(query.data.replace("admin_delete_match_", ""))
        await delete_match(query, match_id)

# ===== Добавление матча =====

async def start_add_match(query, context):
    """Начало добавления матча"""
    user_id = query.from_user.id
    temp_match_data[user_id] = {}
    
    teams = db.get_all_teams()
    
    keyboard = []
    for team in teams:
        keyboard.append([
            InlineKeyboardButton(
                f"{team['name']} ({team['city']})",
                callback_data=f"admin_home_{team['id']}"
            )
        ])
    keyboard.append([InlineKeyboardButton("« Отмена", callback_data="back_to_admin")])
    
    await query.edit_message_text(
        "🏒 *Добавление нового матча*\n\n"
        "Выберите *домашнюю команду*:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )
    
    return ADD_MATCH_HOME

async def add_match_home_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор домашней команды"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    team_id = int(query.data.replace("admin_home_", ""))
    
    temp_match_data[user_id]['home_team'] = team_id
    team = db.get_team(team_id)
    
    teams = db.get_all_teams()
    keyboard = []
    for t in teams:
        if t['id'] != team_id:
            keyboard.append([
                InlineKeyboardButton(
                    f"{t['name']} ({t['city']})",
                    callback_data=f"admin_away_{t['id']}"
                )
            ])
    keyboard.append([InlineKeyboardButton("« Отмена", callback_data="back_to_admin")])
    
    await query.edit_message_text(
        f"🏒 Домашняя команда: *{team['name']}*\n\n"
        f"Теперь выберите *гостевую команду*:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )
    
    return ADD_MATCH_AWAY

async def add_match_away_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор гостевой команды"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    team_id = int(query.data.replace("admin_away_", ""))
    
    temp_match_data[user_id]['away_team'] = team_id
    home = db.get_team(temp_match_data[user_id]['home_team'])
    away = db.get_team(team_id)
    
    await query.edit_message_text(
        f"🏒 *{home['name']}* — *{away['name']}*\n\n"
        f"📅 Введите *дату* матча в формате ГГГГ-ММ-ДД\n"
        f"Например: 2024-03-15",
        parse_mode='Markdown'
    )
    
    return ADD_MATCH_DATE

async def add_match_date_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ввод даты матча"""
    user_id = update.effective_user.id
    date_text = update.message.text
    
    # Валидация даты
    try:
        year, month, day = map(int, date_text.split('-'))
        if len(str(year)) != 4 or month < 1 or month > 12 or day < 1 or day > 31:
            raise ValueError
    except:
        await update.message.reply_text(
            "❌ Неверный формат даты. Используйте ГГГГ-ММ-ДД\n"
            "Например: 2024-03-15"
        )
        return ADD_MATCH_DATE
    
    temp_match_data[user_id]['date'] = date_text
    
    await update.message.reply_text(
        f"📅 Дата: *{date_text}*\n\n"
        f"⏰ Введите *время* матча в формате ЧЧ:ММ\n"
        f"Например: 19:30",
        parse_mode='Markdown'
    )
    
    return ADD_MATCH_TIME

async def add_match_time_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ввод времени матча"""
    user_id = update.effective_user.id
    time_text = update.message.text
    
    # Валидация времени
    try:
        hour, minute = map(int, time_text.split(':'))
        if hour < 0 or hour > 23 or minute < 0 or minute > 59:
            raise ValueError
    except:
        await update.message.reply_text(
            "❌ Неверный формат времени. Используйте ЧЧ:ММ\n"
            "Например: 19:30"
        )
        return ADD_MATCH_TIME
    
    data = temp_match_data[user_id]
    data['time'] = time_text
    
    home = db.get_team(data['home_team'])
    away = db.get_team(data['away_team'])
    
    # Сохраняем матч
    match_id = db.add_match(
        home_team_id=data['home_team'],
        away_team_id=data['away_team'],
        match_date=data['date'],
        match_time=data['time']
    )
    
    # Очищаем временные данные
    del temp_match_data[user_id]
    
    await update.message.reply_text(
        f"✅ *Матч успешно добавлен!*\n\n"
        f"🏒 *{home['name']}* — *{away['name']}*\n"
        f"📅 {data['date']} в {data['time']}\n"
        f"🆔 ID: {match_id}",
        reply_markup=back_to_admin_keyboard(),
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END

# ===== Просмотр и удаление матчей =====

async def list_matches(query, context):
    """Просмотр списка матчей"""
    matches = db.get_all_matches()
    
    if not matches:
        await query.edit_message_text(
            "📋 В базе нет матчей.",
            reply_markup=back_to_admin_keyboard()
        )
        return
    
    text = "📋 *Список матчей*\n\n"
    for match in matches[:10]:  # Показываем последние 10
        text += f"• {match['match_date']} {match['home_name']} - {match['away_name']}\n"
    
    text += "\nВыберите матч для удаления:"
    
    await query.edit_message_text(
        text,
        reply_markup=admin_matches_keyboard(matches),
        parse_mode='Markdown'
    )

async def delete_match(query, match_id):
    """Удаление матча"""
    match = db.get_match(match_id)
    if match:
        db.delete_match(match_id)
        await query.edit_message_text(
            f"✅ Матч *{match['home_name']} - {match['away_name']}* удален.",
            reply_markup=back_to_admin_keyboard(),
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            "❌ Матч не найден.",
            reply_markup=back_to_admin_keyboard()
        )

# ===== Редактирование команд =====

async def edit_teams_menu(query, context):
    """Меню редактирования команд"""
    teams = db.get_all_teams()
    
    text = "🏒 *Редактирование команд*\n\n"
    text += "Выберите команду для редактирования:"
    
    await query.edit_message_text(
        text,
        reply_markup=admin_teams_keyboard(),
        parse_mode='Markdown'
    )

async def edit_team_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор команды для редактирования"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    team_id = int(query.data.replace("admin_edit_team_", ""))
    
    temp_team_edit[user_id] = {'team_id': team_id}
    team = db.get_team(team_id)
    
    text = (
        f"✏️ *Редактирование команды*\n\n"
        f"Команда: *{team['name']}*\n\n"
        f"Что хотите изменить?\n\n"
        f"1. Название: {team['name']}\n"
        f"2. Город: {team['city']}\n"
        f"3. Достижения: {team.get('achievements', 'нет')}\n"
        f"4. Сокращение: {team.get('short_name', 'нет')}\n\n"
        f"Введите номер поля (1-4):"
    )
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown'
    )
    
    return EDIT_TEAM_FIELD

async def edit_team_field_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор поля для редактирования"""
    user_id = update.effective_user.id
    field_num = update.message.text
    
    field_map = {
        '1': 'name',
        '2': 'city',
        '3': 'achievements',
        '4': 'short_name'
    }
    
    if field_num not in field_map:
        await update.message.reply_text(
            "❌ Неверный номер. Введите число от 1 до 4:"
        )
        return EDIT_TEAM_FIELD
    
    field = field_map[field_num]
    temp_team_edit[user_id]['field'] = field
    
    field_names = {
        'name': 'название команды',
        'city': 'город',
        'achievements': 'достижения',
        'short_name': 'сокращенное название'
    }
    
    await update.message.reply_text(
        f"Введите новое значение для *{field_names[field]}*:",
        parse_mode='Markdown'
    )
    
    return EDIT_TEAM_VALUE

async def edit_team_value_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ввод нового значения для поля команды"""
    user_id = update.effective_user.id
    new_value = update.message.text
    
    data = temp_team_edit.get(user_id, {})
    if not data:
        await update.message.reply_text("❌ Ошибка. Начните заново.")
        return ConversationHandler.END
    
    team_id = data['team_id']
    field = data['field']
    
    # Обновляем команду
    db.update_team(team_id, **{field: new_value})
    
    team = db.get_team(team_id)
    
    await update.message.reply_text(
        f"✅ *Команда обновлена!*\n\n"
        f"{team['name']} ({team['city']})",
        reply_markup=back_to_admin_keyboard(),
        parse_mode='Markdown'
    )
    
    # Очищаем временные данные
    del temp_team_edit[user_id]
    
    return ConversationHandler.END

# ===== Рассылка сообщений =====

async def start_broadcast(query, context):
    """Начало рассылки сообщения"""
    user_id = query.from_user.id
    temp_broadcast[user_id] = {}
    
    await query.edit_message_text(
        "📢 *Отправка сообщения всем пользователям*\n\n"
        "Введите текст сообщения для рассылки:",
        parse_mode='Markdown'
    )
    
    return BROADCAST_MESSAGE

async def broadcast_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправка сообщения всем пользователям"""
    user_id = update.effective_user.id
    message_text = update.message.text
    
    # Получаем всех пользователей
    users = db.get_all_users()
    
    if not users:
        await update.message.reply_text(
            "❌ В базе нет пользователей.",
            reply_markup=back_to_admin_keyboard()
        )
        return ConversationHandler.END
    
    # Отправляем сообщение
    sent_count = 0
    failed_count = 0
    
    status_message = await update.message.reply_text(
        f"📤 Отправка сообщения...\n"
        f"Всего пользователей: {len(users)}"
    )
    
    for user_id in users:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"📢 *Сообщение от администрации*\n\n{message_text}",
                parse_mode='Markdown'
            )
            sent_count += 1
            
            # Обновляем статус каждые 10 сообщений
            if sent_count % 10 == 0:
                await status_message.edit_text(
                    f"📤 Отправка...\n"
                    f"Отправлено: {sent_count}/{len(users)}"
                )
        except Exception as e:
            failed_count += 1
            logger.error(f"Ошибка отправки пользователю {user_id}: {e}")
    
    await status_message.edit_text(
        f"✅ *Рассылка завершена!*\n\n"
        f"📊 Статистика:\n"
        f"• Успешно: {sent_count}\n"
        f"• Ошибок: {failed_count}\n"
        f"• Всего: {len(users)}",
        reply_markup=back_to_admin_keyboard(),
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END

# ===== Смена логина/пароля =====

async def change_credentials_menu(query, context):
    """Меню смены логина/пароля"""
    current_login = db.get_admin_login()
    
    await query.edit_message_text(
        f"🔐 *Смена логина и пароля*\n\n"
        f"Текущий логин: {current_login}\n\n"
        f"Введите *новый логин*:",
        parse_mode='Markdown'
    )
    
    return CHANGE_LOGIN

async def change_login_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ввод нового логина"""
    user_id = update.effective_user.id
    new_login = update.message.text
    
    temp_credentials[user_id] = {'login': new_login}
    
    await update.message.reply_text(
        "Введите *новый пароль*:",
        parse_mode='Markdown'
    )
    
    return CHANGE_PASSWORD

async def change_password_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ввод нового пароля"""
    user_id = update.effective_user.id
    new_password = update.message.text
    
    data = temp_credentials.get(user_id, {})
    new_login = data.get('login', '')
    
    # Обновляем credentials
    db.update_admin_credentials(new_login, new_password)
    
    await update.message.reply_text(
        f"✅ *Логин и пароль успешно изменены!*\n\n"
        f"Новый логин: {new_login}",
        reply_markup=back_to_admin_keyboard(),
        parse_mode='Markdown'
    )
    
    # Очищаем временные данные
    del temp_credentials[user_id]
    
    return ConversationHandler.END

# ===== Отмена операций =====

async def cancel_operation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущей операции"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.edit_message_text(
            "❌ Операция отменена.",
            reply_markup=admin_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Операция отменена.",
            reply_markup=admin_main_keyboard()
        )
    
    return ConversationHandler.END