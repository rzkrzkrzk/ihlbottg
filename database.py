import sqlite3
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from models import Team, Match, User

class Database:
    def __init__(self, db_name="ihl_bot.db"):
        self.db_name = db_name
        self.init_db()
    
    def get_connection(self):
        return sqlite3.connect(self.db_name)
    
    def init_db(self):
        """Инициализация таблиц базы данных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Таблица команд
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    city TEXT NOT NULL,
                    short_name TEXT,
                    logo_url TEXT,
                    achievements TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица матчей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    home_team_id INTEGER,
                    away_team_id INTEGER,
                    match_date DATE NOT NULL,
                    match_time TIME NOT NULL,
                    status TEXT DEFAULT 'scheduled',
                    home_score INTEGER DEFAULT NULL,
                    away_score INTEGER DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (home_team_id) REFERENCES teams (id),
                    FOREIGN KEY (away_team_id) REFERENCES teams (id)
                )
            ''')
            
            # Таблица подписок пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    team_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (team_id) REFERENCES teams (id),
                    UNIQUE(user_id, team_id)
                )
            ''')
            
            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    is_admin BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица для хранения отправленных уведомлений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sent_notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    match_id INTEGER NOT NULL,
                    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, match_id)
                )
            ''')
            
            # Таблица настроек админки
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS admin_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    login TEXT NOT NULL,
                    password_hash TEXT NOT NULL
                )
            ''')
            
            conn.commit()
            
            # Инициализируем настройки админки, если их нет
            self.init_admin_settings()
            
            # Добавляем команды, если их нет
            self.init_teams()
    
    def init_admin_settings(self):
        """Инициализация настроек админки"""
        from config import DEFAULT_ADMIN_LOGIN, DEFAULT_ADMIN_PASSWORD
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM admin_settings WHERE id = 1')
            if not cursor.fetchone():
                password_hash = hashlib.sha256(DEFAULT_ADMIN_PASSWORD.encode()).hexdigest()
                cursor.execute('''
                    INSERT INTO admin_settings (id, login, password_hash)
                    VALUES (1, ?, ?)
                ''', (DEFAULT_ADMIN_LOGIN, password_hash))
                conn.commit()
    
    def init_teams(self):
        """Инициализация команд лиги"""
        teams_data = [
            ("Сибирь", "Новосибирск", "СИБ", None, None),
            ("Авангард", "Омск", "АВГ", None, None),
            ("Торпедо", "Нижний Новгород", "ТОР", "Чемпион первого сезона", None),
            ("Северсталь", "Череповец", "СЕВ", "Чемпион второго сезона", None),
            ("ЦСКА", "Москва", "ЦСК", None, None),
            ("Динамо", "Москва", "ДИН", None, None),
            ("Салават Юлаев", "Уфа", "СЮЛ", None, None),
            ("Ак Барс", "Казань", "АКБ", None, None),
            ("Лада", "Тольятти", "ЛАД", None, None),
            ("Адмирал", "Владивосток", "АДМ", None, None),
            ("Нефтехимик", "Нижнекамск", "НХК", None, None),
            ("Металлург", "Магнитогорск", "ММГ", None, None),
        ]
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM teams')
            count = cursor.fetchone()[0]
            
            if count == 0:
                for name, city, short_name, achievements, logo in teams_data:
                    cursor.execute('''
                        INSERT INTO teams (name, city, short_name, achievements, logo_url)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (name, city, short_name, achievements, logo))
                conn.commit()
    
    # ===== Работа с командами =====
    
    def get_all_teams(self) -> List[Dict]:
        """Получение списка всех команд"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM teams ORDER BY name')
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_team(self, team_id: int) -> Optional[Dict]:
        """Получение информации о команде по ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM teams WHERE id = ?', (team_id,))
            row = cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                return dict(zip(columns, row))
            return None
    
    def update_team(self, team_id: int, **kwargs):
        """Обновление информации о команде"""
        allowed_fields = ['name', 'city', 'short_name', 'achievements', 'logo_url']
        updates = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields:
                updates.append(f"{field} = ?")
                values.append(value)
        
        if not updates:
            return
        
        values.append(team_id)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                UPDATE teams 
                SET {', '.join(updates)}
                WHERE id = ?
            ''', values)
            conn.commit()
    
    # ===== Работа с матчами =====
    
    def add_match(self, home_team_id: int, away_team_id: int, match_date: str, match_time: str) -> int:
        """Добавление нового матча"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO matches (home_team_id, away_team_id, match_date, match_time)
                VALUES (?, ?, ?, ?)
            ''', (home_team_id, away_team_id, match_date, match_time))
            conn.commit()
            return cursor.lastrowid
    
    def get_upcoming_matches(self, days: int = 7) -> List[Dict]:
        """Получение ближайших матчей"""
        today = datetime.now().date()
        end_date = today + timedelta(days=days)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, 
                       h.name as home_name, h.city as home_city,
                       a.name as away_name, a.city as away_city
                FROM matches m
                JOIN teams h ON m.home_team_id = h.id
                JOIN teams a ON m.away_team_id = a.id
                WHERE m.match_date >= ? AND m.match_date <= ?
                AND m.status = 'scheduled'
                ORDER BY m.match_date, m.match_time
            ''', (today.isoformat(), end_date.isoformat()))
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_todays_matches(self) -> List[Dict]:
        """Получение матчей на сегодня"""
        today = datetime.now().date().isoformat()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, 
                       h.name as home_name, h.city as home_city,
                       a.name as away_name, a.city as away_city
                FROM matches m
                JOIN teams h ON m.home_team_id = h.id
                JOIN teams a ON m.away_team_id = a.id
                WHERE m.match_date = ?
                ORDER BY m.match_time
            ''', (today,))
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_matches_for_team(self, team_id: int, days: int = 30) -> List[Dict]:
        """Получение ближайших матчей для конкретной команды"""
        today = datetime.now().date()
        end_date = today + timedelta(days=days)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, 
                       h.name as home_name, h.city as home_city,
                       a.name as away_name, a.city as away_city
                FROM matches m
                JOIN teams h ON m.home_team_id = h.id
                JOIN teams a ON m.away_team_id = a.id
                WHERE (m.home_team_id = ? OR m.away_team_id = ?)
                AND m.match_date >= ? AND m.match_date <= ?
                AND m.status = 'scheduled'
                ORDER BY m.match_date, m.match_time
            ''', (team_id, team_id, today.isoformat(), end_date.isoformat()))
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_all_matches(self) -> List[Dict]:
        """Получение всех матчей (для админки)"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, 
                       h.name as home_name, h.city as home_city,
                       a.name as away_name, a.city as away_city
                FROM matches m
                JOIN teams h ON m.home_team_id = h.id
                JOIN teams a ON m.away_team_id = a.id
                ORDER BY m.match_date DESC, m.match_time DESC
            ''')
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def delete_match(self, match_id: int):
        """Удаление матча"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM matches WHERE id = ?', (match_id,))
            conn.commit()
    
    # ===== Работа с подписками =====
    
    def subscribe_user(self, user_id: int, team_id: int) -> bool:
        """Подписка пользователя на команду"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO subscriptions (user_id, team_id)
                    VALUES (?, ?)
                ''', (user_id, team_id))
                conn.commit()
                return cursor.rowcount > 0
        except:
            return False
    
    def unsubscribe_user(self, user_id: int, team_id: int) -> bool:
        """Отписка пользователя от команды"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                DELETE FROM subscriptions
                WHERE user_id = ? AND team_id = ?
            ''', (user_id, team_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def get_user_subscriptions(self, user_id: int) -> List[Dict]:
        """Получение списка команд, на которые подписан пользователь"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT t.* FROM subscriptions s
                JOIN teams t ON s.team_id = t.id
                WHERE s.user_id = ?
                ORDER BY t.name
            ''', (user_id,))
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_subscribers_for_team(self, team_id: int) -> List[int]:
        """Получение списка пользователей, подписанных на команду"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT user_id FROM subscriptions
                WHERE team_id = ?
            ''', (team_id,))
            return [row[0] for row in cursor.fetchall()]
    
    def get_all_users(self) -> List[int]:
        """Получение списка всех пользователей бота"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT user_id FROM users')
            return [row[0] for row in cursor.fetchall()]
    
    # ===== Работа с пользователями =====
    
    def register_user(self, user_id: int, username: str = None, 
                     first_name: str = None, last_name: str = None):
        """Регистрация или обновление пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (user_id, username, first_name, last_name, last_active)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    last_active = CURRENT_TIMESTAMP
            ''', (user_id, username, first_name, last_name))
            conn.commit()
    
    # ===== Работа с админкой =====
    
    def check_admin_credentials(self, login: str, password: str) -> bool:
        """Проверка логина и пароля админа"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM admin_settings 
                WHERE id = 1 AND login = ? AND password_hash = ?
            ''', (login, password_hash))
            return cursor.fetchone() is not None
    
    def update_admin_credentials(self, new_login: str, new_password: str):
        """Обновление логина и пароля админа"""
        password_hash = hashlib.sha256(new_password.encode()).hexdigest()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE admin_settings 
                SET login = ?, password_hash = ?
                WHERE id = 1
            ''', (new_login, password_hash))
            conn.commit()
    
    def get_admin_login(self) -> str:
        """Получение текущего логина админа"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT login FROM admin_settings WHERE id = 1')
            row = cursor.fetchone()
            return row[0] if row else "rzkihl"
    
    # ===== Работа с уведомлениями =====
    
    def is_notification_sent(self, user_id: int, match_id: int) -> bool:
        """Проверка, отправлялось ли уведомление"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id FROM sent_notifications
                WHERE user_id = ? AND match_id = ?
            ''', (user_id, match_id))
            return cursor.fetchone() is not None
    
    def mark_notification_sent(self, user_id: int, match_id: int):
        """Отметить уведомление как отправленное"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO sent_notifications (user_id, match_id)
                VALUES (?, ?)
            ''', (user_id, match_id))
            conn.commit()
    
    def get_matches_for_notification(self, minutes_before: int = 30) -> List[Dict]:
        """Получение матчей, для которых нужно отправить уведомления"""
        now = datetime.now()
        notification_time = now + timedelta(minutes=minutes_before)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, 
                       h.name as home_name, h.city as home_city,
                       a.name as away_name, a.city as away_city
                FROM matches m
                JOIN teams h ON m.home_team_id = h.id
                JOIN teams a ON m.away_team_id = a.id
                WHERE m.match_date = ? 
                AND m.match_time = ?
                AND m.status = 'scheduled'
            ''', (
                notification_time.date().isoformat(),
                notification_time.strftime("%H:%M")
            ))
            
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]