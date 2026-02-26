from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from database import Database

db = Database()

def main_menu_keyboard():
    """Главное меню"""
    keyboard = [
        [InlineKeyboardButton("📅 Расписание матчей", callback_data="schedule")],
        [InlineKeyboardButton("🏒 Команды лиги", callback_data="teams")],
        [InlineKeyboardButton("🔔 Мои подписки", callback_data="my_subscriptions")],
        [InlineKeyboardButton("ℹ️ О боте", callback_data="about")]
    ]
    return InlineKeyboardMarkup(keyboard)

def teams_keyboard():
    """Клавиатура со списком команд"""
    teams = db.get_all_teams()
    keyboard = []
    
    for team in teams:
        # Формируем название кнопки с городом и достижениями
        button_text = f"{team['name']} ({team['city']})"
        if team.get('achievements'):
            button_text += f" - {team['achievements']}"
        
        keyboard.append([
            InlineKeyboardButton(
                button_text, 
                callback_data=f"team_{team['id']}"
            )
        ])
    
    # Добавляем кнопку "Назад"
    keyboard.append([InlineKeyboardButton("« Назад в меню", callback_data="back_to_main")])
    
    return InlineKeyboardMarkup(keyboard)

def team_actions_keyboard(team_id: int, is_subscribed: bool = False):
    """Клавиатура действий для конкретной команды"""
    keyboard = []
    
    # Кнопка подписки/отписки
    if is_subscribed:
        keyboard.append([
            InlineKeyboardButton("🔕 Отписаться от уведомлений", callback_data=f"unsubscribe_{team_id}")
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("🔔 Подписаться на уведомления", callback_data=f"subscribe_{team_id}")
        ])
    
    # Кнопка расписания команды
    keyboard.append([
        InlineKeyboardButton("📅 Матчи команды", callback_data=f"team_matches_{team_id}")
    ])
    
    # Кнопка "Назад к списку"
    keyboard.append([
        InlineKeyboardButton("« Назад к командам", callback_data="teams")
    ])
    
    return InlineKeyboardMarkup(keyboard)

def schedule_keyboard():
    """Клавиатура для расписания"""
    keyboard = [
        [InlineKeyboardButton("📅 На сегодня", callback_data="schedule_today")],
        [InlineKeyboardButton("📅 На неделю", callback_data="schedule_week")],
        [InlineKeyboardButton("« Назад в меню", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def subscriptions_keyboard(user_id: int):
    """Клавиатура со списком подписок пользователя"""
    subscriptions = db.get_user_subscriptions(user_id)
    
    if not subscriptions:
        keyboard = [
            [InlineKeyboardButton("🏒 Подписаться на команду", callback_data="teams")],
            [InlineKeyboardButton("« Назад в меню", callback_data="back_to_main")]
        ]
    else:
        keyboard = []
        for team in subscriptions:
            keyboard.append([
                InlineKeyboardButton(
                    f"🔔 {team['name']} ({team['city']})",
                    callback_data=f"unsubscribe_{team['id']}"
                )
            ])
        keyboard.append([
            InlineKeyboardButton("🏒 Подписаться на ещё одну команду", callback_data="teams")
        ])
        keyboard.append([
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_main")
        ])
    
    return InlineKeyboardMarkup(keyboard)

def admin_main_keyboard():
    """Главная клавиатура админ-панели"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить матч", callback_data="admin_add_match")],
        [InlineKeyboardButton("📋 Список матчей", callback_data="admin_list_matches")],
        [InlineKeyboardButton("🏒 Редактировать команды", callback_data="admin_edit_teams")],
        [InlineKeyboardButton("📢 Отправить всем сообщение", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🔐 Сменить логин/пароль", callback_data="admin_change_credentials")],
        [InlineKeyboardButton("« Выйти из админки", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def admin_teams_keyboard():
    """Клавиатура для редактирования команд"""
    teams = db.get_all_teams()
    keyboard = []
    
    for team in teams:
        keyboard.append([
            InlineKeyboardButton(
                f"✏️ {team['name']}",
                callback_data=f"admin_edit_team_{team['id']}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton("« Назад", callback_data="back_to_admin")])
    
    return InlineKeyboardMarkup(keyboard)

def admin_matches_keyboard(matches):
    """Клавиатура со списком матчей для админки"""
    keyboard = []
    
    for match in matches[:10]:  # Показываем последние 10 матчей
        match_info = f"{match['match_date']} {match['home_name']} - {match['away_name']}"
        keyboard.append([
            InlineKeyboardButton(
                f"❌ {match_info}",
                callback_data=f"admin_delete_match_{match['id']}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton("« Назад", callback_data="back_to_admin")])
    
    return InlineKeyboardMarkup(keyboard)

def back_keyboard():
    """Клавиатура только с кнопкой назад"""
    keyboard = [[InlineKeyboardButton("« Назад", callback_data="back_to_main")]]
    return InlineKeyboardMarkup(keyboard)

def back_to_admin_keyboard():
    """Клавиатура для возврата в админку"""
    keyboard = [[InlineKeyboardButton("« Назад в админку", callback_data="back_to_admin")]]
    return InlineKeyboardMarkup(keyboard)