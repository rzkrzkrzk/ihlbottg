from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List

@dataclass
class Team:
    id: int
    name: str
    city: str
    short_name: Optional[str] = None
    logo_url: Optional[str] = None
    achievements: Optional[str] = None  # например "Чемпион первого сезона"

@dataclass
class Match:
    id: int
    home_team_id: int
    away_team_id: int
    match_date: str  # YYYY-MM-DD
    match_time: str  # HH:MM
    status: str  # scheduled, completed, cancelled
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    home_team_name: Optional[str] = None
    away_team_name: Optional[str] = None

@dataclass
class User:
    user_id: int
    username: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    is_admin: bool = False
    created_at: Optional[str] = None

@dataclass
class AdminSettings:
    login: str
    password_hash: str  # Будем хранить хеш пароля