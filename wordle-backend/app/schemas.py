from datetime import datetime, date
from typing import Optional
from enum import Enum
from beanie import Document, Indexed
from pydantic import BaseModel, Field, field_validator

class LetterStatus(str, Enum):
    EXACT_MATCH = "EXACT_MATCH"
    MISPLACED = "MISPLACED"
    ABSENT = "ABSENT"

# Documento de MongoDB para la palabra por Nivel
class WordLevel(Document):
    level: Indexed(int, unique=True)
    target_word: str

    class Settings:
        name = "word_levels"

# Documento de MongoDB para Métricas del Usuario
class GameSession(Document):
    user_id: Indexed(str)
    level: int
    attempts_count: int = 0
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    time_taken_seconds: Optional[float] = None
    is_completed: bool = False

    class Settings:
        name = "game_sessions"

# Request DTO para iniciar sesión
class StartGameRequest(BaseModel):
    user_id: str
    level: int

# Request DTO para evaluar intento
class GuessRequest(BaseModel):
    session_id: str
    guess: str = Field(..., min_length=1, max_length=10)

    @field_validator('guess')
    @classmethod
    def sanitize(cls, v: str) -> str:
        sanitized = v.strip().upper()
        if not sanitized.isalpha():
            raise ValueError('El intento solo debe contener letras A-Z.')
        return sanitized

class LetterEvaluation(BaseModel):
    letter: str
    status: LetterStatus

class GuessResponse(BaseModel):
    evaluations: list[LetterEvaluation]
    is_won: bool
    attempts_count: int
    time_taken_seconds: Optional[float] = None

class GameStatResponse(BaseModel):
    user_id: str
    level: int
    is_daily: bool  # ⬅️ Añadimos esto para saber el modo de juego
    attempts_count: int
    time_taken_seconds: float

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "dev_user_1",
                "level": 1,
                "is_daily": False,
                "attempts_count": 4,
                "time_taken_seconds": 25.5
            }
        }

class DailyMission(Document):
    mission_date: Indexed(str, unique=True)  # Formato YYYY-MM-DD
    target_word: str

    class Settings:
        name = "daily_missions"

class GameSession(Document):
    user_id: Indexed(str)
    level: int = 1
    is_daily: bool = False  # ⬅️ Bandera para saber si es la misión del día
    target_word: str
    attempts_count: int = 0
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    time_taken_seconds: Optional[float] = None
    is_completed: bool = False

    class Settings:
        name = "game_sessions"

# 3. ACTUALIZACIÓN: Contrato de entrada
class StartGameRequest(BaseModel):
    user_id: str
    level: int = 1
    is_daily: bool = False  # ⬅️ El frontend enviará 'true' si presiona "Reto Diario"