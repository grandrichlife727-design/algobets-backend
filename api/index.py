"""
Algobets AI - Vercel Serverless API
====================================
Serverless version for free deployment on Vercel
"""

import json
import os
import httpx
from datetime import datetime

# Vercel serverless function handler
def handler(request):
    """Main handler for Vercel serverless function."""

    # CORS headers
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }

    # Handle OPTIONS preflight
    if request.method == "OPTIONS":
        return {"statusCode": 200, "headers": headers, "body": ""}

    # Get API key from environment
    odds_api_key = os.environ.get("ODDS_API_KEY", "b3b4f81601f48586565146d01757a1e8")

    path = request.url.path if hasattr(request, 'url') else "/"
    query_params = request.query_params if hasattr(request, 'query_params') else {}

    # Sports to fetch
    SPORTS = ["basketball_nba", "icehockey_nhl", "basketball_ncaab", "baseball_mlb"]

    SPORT_META = {
        "basketball_nba": {"label": "NBA", "emoji": "🏀", "color": "#FF6B00"},
        "icehockey_nhl": {"label": "NHL", "emoji": "🏒", "color": "#FF0000"},
        "basketball_ncaab": {"label": "NCAAB", "emoji": "🎓", "color": "#FFCB05"},
        "baseball_mlb": {"label": "MLB", "emoji": "⚾", "color": "#002D72"},
    }

    async def fetch_games(sport_key):
        """Fetch games from Odds API."""
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/"

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(url, params={
                    "apiKey": odds_api_key,
                    "regions": "us",
                    "markets": "h2h",
                    "oddsFormat": "american",
                })

                if r.status_code != 200:
                    return []

                data = r.json()
                games = []

                for game in data:
                    home_team = game.get("home_team", "")
                    away_team = game.get("away_team", "")

                    bookmakers = game.get("bookmakers", [])
                    if not bookmakers:
                        continue

                    home_ml = None
                    away_ml = None

                    for bm in bookmakers:
                        for market in bm.get("markets", []):
                            if market.get("key") != "h2h":
                                continue

                            for outcome in market.get("outcomes", []):
                                name = outcome.get("name", "")
                                price = outcome.get("price")

                                if name == home_team and (home_ml is None or price < home_ml):
                                    home_ml = price
                                elif name == away_team and (away_ml is None or price < away_ml):
                                    away_ml = price

                    if home_ml and away_ml:
                        games.append({
                            "sport_key": sport_key,
                            "home_team": home_team,
                            "away_team": away_team,
                            "commence_time": game.get("commence_time", ""),
                            "home_ml": home_ml,
                            "away_ml": away_ml,
                        })

                return games

        except Exception as e:
            print(f"Error fetching {sport_key}: {e}")
            return []

    def calculate_implied_probability(odds):
        """Convert American odds to implied probability."""
        if odds > 0:
            return 100 / (odds + 100)
        else:
            return abs(odds) / (abs(odds) + 100)

    def calculate_vig_removed(home_odds, away_odds):
        """Remove vig to get fair probabilities."""
        home_implied = calculate_implied_probability(home_odds)
        away_implied = calculate_implied_probability(away_odds)

        total = home_implied + away_implied
        home_fair = home_implied / total
        away_fair = away_implied / total

        return home_fair, away_fair

    def generate_pick(game):
        """Generate a pick based on odds analysis."""
        home_odds = game.get("home_ml")
        away_odds = game.get("away_ml")

        if not home_odds or not away_odds:
            return None

        home_fair, away_fair = calculate_vig_removed(home_odds, away_odds)

        # Simple ML: bet on team with >55% fair probability
        if home_fair > 0.55:
            bet_side = game.get("home_team")
            bet_odds = home_odds
            edge = (home_fair - calculate_implied_probability(home_odds)) * 100
        elif away_fair > 0.55:
            bet_side = game.get("away_team")
            bet_odds = away_odds
            edge = (away_fair - calculate_implied_probability(away_odds)) * 100
        else:
            return None

        # Calculate confidence
        confidence = int(min(95, 50 + abs(home_fair - 0.5) * 100))

        sport_meta = SPORT_META.get(
            game.get("sport_key", ""),
            {"label": "Unknown", "emoji": "🎯", "color": "#888888"}
        )

        return {
            "id": f"{game.get('sport_key')}_{game.get('home_team')}_{game.get('away_team')}",
            "sport_key": game.get("sport_key"),
            "sport_label": sport_meta["label"],
            "sport_emoji": sport_meta["emoji"],
            "sport_color": sport_meta["color"],
            "home_team": game.get("home_team"),
            "away_team": game.get("away_team"),
            "game": f"{game.get('away_team')} @ {game.get('home_team')}",
            "game_time": game.get("commence_time"),
            "bet": bet_side,
            "bet_type": "moneyline",
            "odds": bet_odds,
            "edge": round(edge, 1),
            "confidence": confidence,
            "fair_prob": round(home_fair * 100, 1) if bet_side == game.get("home_team") else round(away_fair * 100, 1),
        }

    # Run async code
    import asyncio

    async def main():
        all_picks = []

        for sport in SPORTS:
            games = await fetch_games(sport)

            for game in games:
                pick = generate_pick(game)
                if pick:
                    all_picks.append(pick)

        # Sort by confidence
        all_picks.sort(key=lambda x: x.get("confidence", 0), reverse=True)

        return {
            "picks": all_picks[:25],
            "total": len(all_picks),
            "sports_covered": SPORTS,
        }

    result = asyncio.run(main())

    return {
        "statusCode": 200,
        "headers": headers,
        "body": json.dumps(result)
    }
