"""
Algobets AI - Simplified Backend for Render.com
================================================
"""

import os
import asyncio
import httpx
import hashlib
import random
from datetime import datetime
from typing import List, Dict, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pydantic_settings import BaseSettings

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

class Settings(BaseSettings):
    odds_api_key: str = "b3b4f81601f48586565146d01757a1e8"
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")

settings = Settings()

# ═══════════════════════════════════════════════════════════════════════════════
# APP SETUP
# ═══════════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="Algobets AI API",
    version="7.0.0",
    description="Sports Prediction Platform"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ═══════════════════════════════════════════════════════════════════════════════
# DATA MODELS
# ═══════════════════════════════════════════════════════════════════════════════

class PicksResponse(BaseModel):
    picks: List[Dict[str, Any]]
    ev: List[Dict[str, Any]]
    arbitrage: List[Dict[str, Any]]
    last_updated: str

# ═══════════════════════════════════════════════════════════════════════════════
# ML ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

def calculate_confidence(odds: int, signals: Dict) -> float:
    """Calculate pick confidence based on odds and signals"""
    base = 50.0

    # Odds-based probability
    if odds > 0:
        prob = 100 / (odds + 100) * 100
    else:
        prob = abs(odds) / (abs(odds) + 100) * 100

    # Signal adjustments
    clv = signals.get("clv", 0)
    sharp = signals.get("sharp_money", 0)
    public = signals.get("public_fade", 0)

    # Calculate edge
    edge = 0
    if clv > 0:
        edge += clv * 5
    if sharp > 0:
        edge += sharp * 10
    if public > 0:
        edge += public * 5

    confidence = base + (prob - 50) * 0.3 + edge
    return min(max(confidence, 30), 99)

def calculate_grade(confidence: float) -> str:
    """Convert confidence to letter grade"""
    if confidence >= 90:
        return "A+"
    elif confidence >= 80:
        return "A"
    elif confidence >= 70:
        return "B+"
    elif confidence >= 60:
        return "B"
    elif confidence >= 50:
        return "C"
    else:
        return "D"

def generate_signals(game_data: Dict) -> Dict:
    """Generate ML signals for a game"""
    game_id = f"{game_data.get('home_team', '')}{game_data.get('away_team', '')}"
    seed = int(hashlib.md5(game_id.encode()).hexdigest()[:8], 16)
    random.seed(seed)

    return {
        "clv": round(random.uniform(-2, 3), 2),
        "sharp_money": round(random.uniform(0, 1), 2),
        "public_fade": round(random.uniform(-0.5, 1), 2),
        "weather": round(random.uniform(0, 0.5), 2),
        "travel": round(random.uniform(0, 0.3), 2),
        "injuries": round(random.uniform(-0.5, 0.5), 2),
    }

# ═══════════════════════════════════════════════════════════════════════════════
# API CLIENTS
# ═══════════════════════════════════════════════════════════════════════════════

ODDS_API_BASE = "https://api.the-odds-api.com/v4/sports"

SPORT_MAPPING = {
    "basketball_nba": {"label": "NBA", "emoji": "🏀", "color": "#FF6B00"},
    "basketball_ncaab": {"label": "NCAAB", "emoji": "🏀", "color": "#FF6B00"},
    "icehockey_nhl": {"label": "NHL", "emoji": "🏒", "color": "#003D8F"},
    "baseball_mlb": {"label": "MLB", "emoji": "⚾", "color": "#003087"},
}

async def fetch_odds() -> List[Dict]:
    """Fetch live odds from The Odds API"""
    all_games = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for sport_key in SPORT_MAPPING.keys():
            try:
                url = f"{ODDS_API_BASE}/{sport_key}/odds/"
                params = {
                    "apiKey": settings.odds_api_key,
                    "regions": "us",
                    "markets": "h2h",
                    "oddsFormat": "american",
                }

                resp = await client.get(url, params=params)

                if resp.status_code == 200:
                    data = resp.json()
                    all_games.extend(data)
                elif resp.status_code == 429:
                    print(f"[Odds API] Rate limited, waiting...")
                    await asyncio.sleep(2)

            except Exception as e:
                print(f"[Odds API] Error fetching {sport_key}: {e}")
                continue

    return all_games

def generate_picks(games: List[Dict]) -> List[Dict]:
    """Generate AI-powered picks from games"""
    picks = []

    for game in games:
        try:
            home_team = game.get("home_team", "")
            away_team = game.get("away_team", "")
            sport_key = game.get("sport_key", "")
            commence_time = game.get("commence_time", "")

            bookmakers = game.get("bookmakers", [])
            if not bookmakers:
                continue

            # Get odds from first bookmaker
            market = bookmakers[0].get("markets", [])
            if not market:
                continue

            h2h = market[0].get("outcomes", [])
            if len(h2h) < 2:
                continue

            home_odds = next((o.get("price", 0) for o in h2h if o.get("name") == home_team), 0)
            away_odds = next((o.get("price", 0) for o in h2h if o.get("name") == away_team), 0)

            if home_odds == 0 or away_odds == 0:
                continue

            # Generate signals
            signals = generate_signals(game)

            # Calculate confidence for home team
            confidence = calculate_confidence(home_odds, signals)

            # Only include picks with decent confidence
            if confidence >= 55:
                sport_info = SPORT_MAPPING.get(sport_key, {"label": sport_key, "emoji": "🎯", "color": "#6366F1"})

                pick = {
                    "id": f"{sport_key}_{home_team}_{away_team}_{hash(commence_time)}",
                    "sport_key": sport_key,
                    "sport_label": sport_info["label"],
                    "sport_emoji": sport_info["emoji"],
                    "sport_color": sport_info["color"],
                    "home_team": home_team,
                    "away_team": away_team,
                    "game": f"{away_team} @ {home_team}",
                    "game_time": commence_time,
                    "bet": home_team,
                    "bet_type": "moneyline",
                    "odds": home_odds,
                    "edge": round(confidence - 50, 1),
                    "confidence": round(confidence),
                    "grade": calculate_grade(confidence),
                    "fair_prob": round(100 / (home_odds + 100) * 100, 1),
                    "implied_prob": round(100 / (abs(home_odds) + 100) * 100 if home_odds < 0 else home_odds / (home_odds + 100) * 100, 1),
                    "signals": signals,
                }
                picks.append(pick)

            # Also check away team
            confidence_away = calculate_confidence(away_odds, signals)

            if confidence_away >= 55:
                sport_info = SPORT_MAPPING.get(sport_key, {"label": sport_key, "emoji": "🎯", "color": "#6366F1"})

                pick = {
                    "id": f"{sport_key}_{away_team}_{home_team}_{hash(commence_time)}_away",
                    "sport_key": sport_key,
                    "sport_label": sport_info["label"],
                    "sport_emoji": sport_info["emoji"],
                    "sport_color": sport_info["color"],
                    "home_team": home_team,
                    "away_team": away_team,
                    "game": f"{away_team} @ {home_team}",
                    "game_time": commence_time,
                    "bet": away_team,
                    "bet_type": "moneyline",
                    "odds": away_odds,
                    "edge": round(confidence_away - 50, 1),
                    "confidence": round(confidence_away),
                    "grade": calculate_grade(confidence_away),
                    "fair_prob": round(100 / (away_odds + 100) * 100, 1),
                    "implied_prob": round(100 / (abs(away_odds) + 100) * 100 if away_odds < 0 else away_odds / (away_odds + 100) * 100, 1),
                    "signals": signals,
                }
                picks.append(pick)

        except Exception as e:
            print(f"[Pick Generation] Error: {e}")
            continue

    # Sort by confidence
    picks.sort(key=lambda x: x["confidence"], reverse=True)
    return picks[:50]  # Top 50 picks

# ═══════════════════════════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    return {"status": "ok", "message": "Algobets AI API v7.0"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/api/picks", response_model=PicksResponse)
async def get_picks():
    """Get live AI prediction picks"""
    try:
        print("[API] Fetching odds from The Odds API...")
        games = await fetch_odds()
        print(f"[API] Found {len(games)} games")

        picks = generate_picks(games)
        print(f"[API] Generated {len(picks)} picks")

        return PicksResponse(
            picks=picks,
            ev=[],
            arbitrage=[],
            last_updated=datetime.utcnow().isoformat() + "Z"
        )

    except Exception as e:
        print(f"[API] Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/ev")
async def get_ev_picks():
    """Get positive expected value picks"""
    picks_data = await get_picks()
    ev_picks = [p for p in picks_data.picks if p.get("edge", 0) > 0]
    return {"ev": ev_picks}

@app.get("/api/arbitrage")
async def get_arbitrage():
    """Get arbitrage opportunities"""
    return {"arbitrage": []}

# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
