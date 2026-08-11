
import random
import httpx
import logging
from datetime import date, timedelta, datetime
from typing import List, Optional
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from collections import Counter

from app.schemas import (
    DailyMission, GameSession, StartGameRequest, 
    GuessRequest, GuessResponse, LetterEvaluation, LetterStatus, GameStatResponse
)

logger = logging.getLogger("wordle_logger")
logging.basicConfig(level=logging.INFO)

# --- MOTOR 1: Diccionario Dinámico (Fallback) ---
FALLBACK_WORD_BANK = {
    5: ["CLAVE", "DATOS", "VIRUS"],
    6: ["PYTHON", "HACKER", "SCRIPT"],
    7: ["SISTEMA", "FASTAPI"]
}

def sanitize_api_word(word: str) -> str:
    word = word.upper()
    replacements = (("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"), ("Ü", "U"))
    for a, b in replacements:
        word = word.replace(a, b)
    return word

async def generate_word_for_level(level: int) -> str:
    if level < 7:
        length = 5
    elif 7 <= level <= 9:
        length = 6
    else:
        length = 7
        
    api_url = f"https://random-word-api.herokuapp.com/word?lang=es&length={length}"
    try:
        # Petición asíncrona a la API del diccionario externo
        async with httpx.AsyncClient() as client:
            response = await client.get(api_url, timeout=5.0)
            if response.status_code == 200:
                data = response.json()
                if data:
                    return sanitize_api_word(data[0])
    except Exception as e:
        logger.warning(f"Fallback activado. Error API: {e}")
        
    return random.choice(FALLBACK_WORD_BANK.get(length, ["CLAVE"]))


# --- INICIALIZACIÓN Y POBLADO DE BD ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    MONGO_URI = "mongodb://admin:secretpassword@localhost:27017/?authSource=admin"
    client = AsyncIOMotorClient(MONGO_URI)
    
    # Registramos ambas colecciones
    await init_beanie(database=client["wordle_db"], document_models=[GameSession, DailyMission])
    
    # Seeding: Pre-cargar algunas misiones diarias si la colección está vacía
    if await DailyMission.count() == 0:
        today = date.today().isoformat() # Ej: "2024-03-15"
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        
        await DailyMission(mission_date=today, target_word="FUEGO").insert()
        await DailyMission(mission_date=tomorrow, target_word="TIEMPO").insert()
        logger.info("[DB SEED] Misiones diarias inicializadas.")
        
    yield

app = FastAPI(title="Wordle Híbrido API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Permite que React (puerto 5173) se conecte
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# --- ENDPOINT CENTRAL DE INICIO ---
@app.post("/api/v1/game/start", status_code=status.HTTP_201_CREATED)
async def start_game(payload: StartGameRequest):
    
    # RUTA A: Misión Diaria (Base de Datos)
    if payload.is_daily:
        today_str = date.today().isoformat()
        mission = await DailyMission.find_one(DailyMission.mission_date == today_str)
        
        if not mission:
            raise HTTPException(status_code=404, detail="La misión de hoy aún no está disponible.")
            
        target = mission.target_word
        msg = f"Misión diaria ({today_str}) cargada."
        
    # RUTA B: Nivel Estándar (Diccionario Dinámico Externo)
    else:
        target = await generate_word_for_level(payload.level)
        msg = f"Reto nivel {payload.level} generado dinámicamente."

    # Crear la sesión unificada
    session = GameSession(
        user_id=payload.user_id,
        level=payload.level if not payload.is_daily else 0, # Nivel 0 para indicar que es reto diario
        is_daily=payload.is_daily,
        target_word=target
    )
    await session.insert()

    logger.info(f"[NUEVO JUEGO] User: {payload.user_id} | Diario: {payload.is_daily} | Palabra: {target}")

    return {
        "session_id": str(session.id),
        "word_length": len(target),
        "message": msg
    }
    
# --- ENDPOINT DE VALIDACIÓN DE INTENTOS ---
@app.post("/api/v1/game/guess", response_model=GuessResponse)
async def evaluate_guess(payload: GuessRequest):
    session = await GameSession.get(payload.session_id)
    
    if not session or session.is_completed:
        raise HTTPException(status_code=400, detail="Sesión no válida o ya finalizada.")

    # Leemos la palabra oculta directamente de la base de datos
    target = session.target_word  
    guess = payload.guess

    if len(guess) != len(target):
        raise HTTPException(
            status_code=400, 
            detail=f"La palabra debe tener exactamente {len(target)} letras."
        )

    # Actualizamos el contador de intentos
    session.attempts_count += 1

    evaluations = [None] * len(guess)
    target_freq = Counter(target)

    # Pase 1: Coincidencia Exacta (Verde)
    for i in range(len(guess)):
        if guess[i] == target[i]:
            evaluations[i] = LetterEvaluation(letter=guess[i], status=LetterStatus.EXACT_MATCH)
            target_freq[guess[i]] -= 1

    # Pase 2: Coincidencia Parcial (Amarillo) / Ausente (Gris)
    for i in range(len(guess)):
        if evaluations[i] is not None:
            continue
        
        char = guess[i]
        if target_freq.get(char, 0) > 0:
            evaluations[i] = LetterEvaluation(letter=char, status=LetterStatus.MISPLACED)
            target_freq[char] -= 1
        else:
            evaluations[i] = LetterEvaluation(letter=char, status=LetterStatus.ABSENT)

    is_won = all(ev.status == LetterStatus.EXACT_MATCH for ev in evaluations)

    # Si adivinó la palabra, registramos el tiempo de victoria
    if is_won:
        session.is_completed = True
        session.end_time = datetime.utcnow()
        session.time_taken_seconds = round((session.end_time - session.start_time).total_seconds(), 2)

    await session.save()

    return GuessResponse(
        evaluations=evaluations,
        is_won=is_won,
        attempts_count=session.attempts_count,
        time_taken_seconds=session.time_taken_seconds
    )

@app.get("/api/v1/game/stats", response_model=List[GameStatResponse])
async def get_global_stats(level: Optional[int] = None, is_daily: Optional[bool] = None):
    """
    Devuelve las partidas completadas.
    Permite filtrar por nivel (?level=X) o por si es misión diaria (?is_daily=true).
    Ordena por los más rápidos.
    """
    query = GameSession.find(GameSession.is_completed == True)
    
    if level is not None:
        query = query.find(GameSession.level == level)
    if is_daily is not None:
        query = query.find(GameSession.is_daily == is_daily)
        
    sessions = await query.sort(+GameSession.time_taken_seconds).to_list()
    
    return [
        GameStatResponse(
            user_id=s.user_id,
            level=s.level,
            is_daily=s.is_daily,
            attempts_count=s.attempts_count,
            time_taken_seconds=s.time_taken_seconds
        ) for s in sessions
    ]


# 2. Obtener estadísticas de un usuario específico
@app.get("/api/v1/game/stats/user/{user_id}", response_model=List[GameStatResponse])
async def get_user_stats(user_id: str):
    """
    Devuelve el historial completo de un jugador, ordenado por nivel.
    """
    sessions = await GameSession.find(
        GameSession.user_id == user_id,
        GameSession.is_completed == True
    ).sort(+GameSession.level).to_list()
    
    return [
        GameStatResponse(
            user_id=s.user_id,
            level=s.level,
            is_daily=s.is_daily,
            attempts_count=s.attempts_count,
            time_taken_seconds=s.time_taken_seconds
        ) for s in sessions
    ]