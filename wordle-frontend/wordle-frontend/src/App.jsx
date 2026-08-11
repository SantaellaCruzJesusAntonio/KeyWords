import React, { useState } from 'react';
import './App.css';

const API_BASE = 'http://127.0.0.1:8000/api/v1/game';

export default function App() {
  // Estados Globales del Jugador
  const [userId, setUserId] = useState('dev_user_1');
  
  // Estados de la Sesión de Juego
  const [sessionId, setSessionId] = useState(null);
  const [isDailyMode, setIsDailyMode] = useState(false);
  const [level, setLevel] = useState(1);
  const [wordLength, setWordLength] = useState(5);
  
  // Estados del Tablero
  const [guess, setGuess] = useState('');
  const [attempts, setAttempts] = useState([]);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState('');

  // 🚀 INICIAR PARTIDA
  const handleStartGame = async (dailyFlag) => {
    setError('');
    setAttempts([]);
    setStats(null);
    setIsDailyMode(dailyFlag);
    setGuess('');

    try {
      const payload = {
        user_id: userId,
        level: dailyFlag ? 0 : Number(level),
        is_daily: dailyFlag
      };

      const res = await fetch(`${API_BASE}/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Error al conectar con el servidor.");

      setSessionId(data.session_id);
      setWordLength(data.word_length);
    } catch (err) {
      setError(err.message);
    }
  };

  // 🎯 ENVIAR INTENTO
  const handleGuess = async (e) => {
    e.preventDefault();
    setError('');

    if (guess.length !== wordLength) {
      setError(`La palabra debe tener exactamente ${wordLength} letras.`);
      return;
    }

    try {
      const res = await fetch(`${API_BASE}/guess`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, guess })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);

      setAttempts((prev) => [...prev, data.evaluations]);
      setGuess('');

      if (data.is_won) {
        setStats({
          attempts: data.attempts_count,
          time: data.time_taken_seconds
        });
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const handleNextLevel = () => {
    const nextLevel = level + 1;
    setLevel(nextLevel);
    handleStartGame(false);
  };

  // ⬅️ NUEVO: FUNCIÓN PARA REGRESAR AL MENÚ
  const handleGoBack = () => {
    setSessionId(null);
    setGuess('');
    setAttempts([]);
    setStats(null);
    setError('');
  };

  return (
    <div className="game-container">
      <header>
        <h1>Wordle Portfolio</h1>
        <p className="subtitle">React Frontend + FastAPI Híbrido</p>
      </header>

      {!sessionId ? (
        <div className="menu-card">
          <h2>Configuración de Jugador</h2>
          <input 
            type="text" 
            placeholder="Tu ID de Jugador" 
            value={userId} 
            onChange={(e) => setUserId(e.target.value)} 
            className="user-input"
          />
          
          <div className="mode-selection">
            <div className="mode-card">
              <h3>📅 Misión Diaria</h3>
              <p>Una palabra fija igual para todos. ¡Desbloquea el reto de hoy!</p>
              <button className="btn-daily" onClick={() => handleStartGame(true)}>
                Jugar Reto Diario
              </button>
            </div>
            
            <div className="mode-card">
              <h3>🚀 Juego Infinito</h3>
              <p>Palabras dinámicas por niveles. Supera tus propios límites.</p>
              <div className="level-selector">
                <label>Empezar en Nivel: </label>
                <input 
                  type="number" 
                  min="1" 
                  value={level} 
                  onChange={(e) => setLevel(Number(e.target.value))} 
                />
              </div>
              <button className="btn-infinite" onClick={() => handleStartGame(false)}>
                Modo Infinito
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          {/* NUEVO: BOTÓN DE REGRESAR */}
          <div className="game-header-actions">
            <button className="btn-back" onClick={handleGoBack}>
              ⬅️ Regresar al Menú
            </button>
          </div>

          <div className="session-info">
            <span>Jugador: <b>{userId}</b></span>
            <span className="badge">
              {isDailyMode ? "🌟 Misión Diaria" : `Nivel: ${level}`}
            </span>
          </div>
          
          <div className="grid">
            {/* Historial de Intentos ya validados */}
            {attempts.map((attempt, rowIdx) => (
              <div key={rowIdx} className="row">
                {attempt.map((item, colIdx) => (
                  <div key={colIdx} className={`cell ${item.status.toLowerCase()}`}>
                    {item.letter}
                  </div>
                ))}
              </div>
            ))}

            {/* Fila activa reactiva mientras el usuario escribe */}
            {!stats && (
              <div className="row active-row">
                {Array.from({ length: wordLength }).map((_, idx) => (
                  <div key={idx} className={`cell ${guess[idx] ? 'filled' : ''}`}>
                    {guess[idx] || ''}
                  </div>
                ))}
              </div>
            )}
          </div>

          {!stats ? (
            <form onSubmit={handleGuess} className="input-form">
              <input
                type="text"
                value={guess}
                maxLength={wordLength}
                onChange={(e) => setGuess(e.target.value.toUpperCase())}
                placeholder={`Escribe aquí...`}
                autoFocus
              />
              <button type="submit">Validar</button>
            </form>
          ) : (
            <div className="win-card">
              <h3>🏆 ¡Completado!</h3>
              <div className="stats-row">
                <span>⏱️ Tiempo: {stats.time}s</span>
                <span>🎯 Intentos: {stats.attempts}</span>
              </div>
              
              <div className="action-buttons">
                {isDailyMode ? (
                  <button onClick={handleGoBack}>Volver al Menú</button>
                ) : (
                  <button className="btn-infinite" onClick={handleNextLevel}>Siguiente Nivel ➡️</button>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {error && <div className="error-message">{error}</div>}
    </div>
  );
}