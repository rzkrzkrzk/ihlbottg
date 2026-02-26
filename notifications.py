import logging
from datetime import datetime
from telegram import Bot
from telegram.ext import ContextTypes
from database import Database
from config import REMINDER_MINUTES, LEAGUE_CHANNEL

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self, bot: Bot):
        self.bot = bot
        self.db = Database()
    
    async def check_and_send_reminders(self, context: ContextTypes.DEFAULT_TYPE):
        """Проверка и отправка напоминаний о матчах"""
        logger.info("Проверка необходимости отправки напоминаний...")
        
        # Получаем матчи, которые начнутся через REMINDER_MINUTES минут
        matches = self.db.get_matches_for_notification(REMINDER_MINUTES)
        
        if not matches:
            logger.info("Нет матчей для напоминаний")
            return
        
        logger.info(f"Найдено {len(matches)} матчей для напоминаний")
        
        for match in matches:
            await self.send_match_reminders(match)
    
    async def send_match_reminders(self, match: dict):
        """Отправка напоминаний подписчикам о конкретном матче"""
        # Получаем подписчиков обеих команд
        home_subscribers = self.db.get_subscribers_for_team(match['home_team_id'])
        away_subscribers = self.db.get_subscribers_for_team(match['away_team_id'])
        
        # Объединяем и убираем дубликаты
        all_subscribers = set(home_subscribers + away_subscribers)
        
        # Формируем сообщение для каждой команды отдельно
        for user_id in all_subscribers:
            # Проверяем, не отправляли ли уже уведомление об этом матче
            if self.db.is_notification_sent(user_id, match['id']):
                continue
            
            # Определяем, за какую команду болеет пользователь
            user_teams = self.db.get_user_subscriptions(user_id)
            user_team_ids = [t['id'] for t in user_teams]
            
            # Формируем персонализированное сообщение
            if match['home_team_id'] in user_team_ids:
                # Пользователь болеет за домашнюю команду
                message = (
                    f"⏰ *Скоро матч!*\n\n"
                    f"Твоя команда *{match['home_name']}* играет против *{match['away_name']}*\n"
                    f"📅 {match['match_date']} в {match['match_time']}\n\n"
                    f"Не пропусти игру! За всеми новостями следи {LEAGUE_CHANNEL}!"
                )
            elif match['away_team_id'] in user_team_ids:
                # Пользователь болеет за гостевую команду
                message = (
                    f"⏰ *Скоро матч!*\n\n"
                    f"Твоя команда *{match['away_name']}* играет против *{match['home_name']}*\n"
                    f"📅 {match['match_date']} в {match['match_time']}\n\n"
                    f"Не пропусти игру! За всеми новостями следи {LEAGUE_CHANNEL}!"
                )
            else:
                # На всякий случай, если пользователь подписан на обе команды
                message = (
                    f"⏰ *Скоро матч!*\n\n"
                    f"🏒 *{match['home_name']}* — *{match['away_name']}*\n"
                    f"📅 {match['match_date']} в {match['match_time']}\n\n"
                    f"Не пропусти игру! За всеми новостями следи {LEAGUE_CHANNEL}!"
                )
            
            try:
                await self.bot.send_message(
                    chat_id=user_id,
                    text=message,
                    parse_mode='Markdown'
                )
                self.db.mark_notification_sent(user_id, match['id'])
                logger.info(f"Уведомление отправлено пользователю {user_id}")
            except Exception as e:
                logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")
        
        logger.info(f"Обработаны уведомления для матча {match['id']}")