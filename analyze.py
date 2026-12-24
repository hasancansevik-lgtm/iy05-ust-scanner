import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_URL = "https://api.openligadb.de"

SEASONS = [2026, 2025, 2024]
MAX_HISTORY = 30
MAX_MATCHES = 10
MIN_RATE = 85
MAX_TRACKED = 100

TARGET_LEAGUES = [
    "bundesliga",
    "premier league",
    "la liga",
    "laliga",
    "serie a",
    "süper lig",
    "super lig",
    "ligue 1",
    "champions league",
    "europa league"
]


def api_get(path):
    url = BASE_URL + path

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "iy05-ust-scanner/1.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def get_available_leagues(season):
    try:
        data = api_get(f"/getavailableleagues/{season}")
        return data if isinstance(data, list) else []
    except Exception as error:
        print("LEAGUE ERROR:", season, error)
        return []


def is_target_league(name):
    name = (name or "").lower()
    return any(term in name for term in TARGET_LEAGUES)


def get_match_data(shortcut, season):
    try:
        time.sleep(0.25)
        data = api_get(
            f"/getmatchdata/{shortcut}/{season}"
        )
        return data if isinstance(data, list) else []
    except Exception as error:
        print("MATCH DATA ERROR:", shortcut, season, error)
        return []


def get_halftime_ids():
    try:
        data = api_get("/getresulttypes")
        return {
            str(item["id"])
            for item in data
            if item.get("kind") == "HalfTime"
        }
    except Exception as error:
        print("RESULT TYPE ERROR:", error)
        return set()


def get_halftime_score(match, halftime_ids):
    for result in match.get("matchResults") or []:
        result_type = str(result.get("resultTypeID", ""))
        result_name = (
            result.get("resultName") or ""
        ).lower()

        is_halftime = (
            result_type in halftime_ids
            or "halbzeit" in result_name
            or "half-time" in result_name
            or "halftime" in result_name
        )

        if is_halftime:
            home = result.get("pointsTeam1")
            away = result.get("pointsTeam2")

            if home is not None and away is not None:
                return int(home), int(away)

    return None


def team_id(match, side):
    team = match.get(side) or {}
    return team.get("teamInfoId")


def team_name(match, side):
    team = match.get(side) or {}
    return team.get("teamName", "Unknown")


def match_date(match):
    value = match.get("matchDateTime")
    if not value:
        return ""

    return value[:10]


def calculate_rate(matches, selected_team_id, halftime_ids):
    history = []

    for match in matches:
        if not match.get("matchIsFinished"):
            continue

        home_id = team_id(match, "team1")
        away_id = team_id(match, "team2")

        if selected_team_id not in [home_id, away_id]:
            continue

        score = get_halftime_score(match, halftime_ids)

        if score is None:
            continue

        history.append({
            "date": match_date(match),
            "score": score
        })

    history.sort(
        key=lambda item: item["date"],
        reverse=True
    )

    history = history[:MAX_HISTORY]

    if len(history) < MAX_HISTORY:
        return None, len(history)

    successful = sum(
        1 for item in history
        if item["score"][0] + item["score"][1] >= 1
    )

    return successful / MAX_HISTORY * 100, MAX_HISTORY


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )


def main():
    today = datetime.now(
        ZoneInfo("Europe/Istanbul")
    ).date().isoformat()

    halftime_ids = get_halftime_ids()

    if not halftime_ids:
        print("WARNING: HalfTime result type not confirmed.")

    league_matches = {}
    all_matches_by_id = {}

    for season in SEASONS:
        leagues = get_available_leagues(season)

        for league in leagues:
            name = league.get("leagueName", "")
            shortcut = league.get("leagueShortcut", "")

            if not shortcut or not is_target_league(name):
                continue

            key = shortcut

            if key not in league_matches:
                league_matches[key] = {
                    "name": name,
                    "matches": []
                }

            matches = get_match_data(shortcut, season)

            league_matches[key]["matches"].extend(matches)

            for match in matches:
                match_id = match.get("matchID")
                if match_id:
                    all_matches_by_id[str(match_id)] = match

    print("Leagues found:", len(league_matches))
    print("Total fixtures:", len(all_matches_by_id))

    candidates = []

    for shortcut, league in league_matches.items():
        matches = league["matches"]

        for match in matches:
            if match_date(match) != today:
                continue

            home_id = team_id(match, "team1")
            away_id = team_id(match, "team2")

            if not home_id or not away_id:
                continue

            home_rate, home_count = calculate_rate(
                matches, home_id, halftime_ids
            )

            away_rate, away_count = calculate_rate(
                matches, away_id, halftime_ids
            )

            if home_rate is None or away_rate is None:
                continue

            combined = (home_rate + away_rate) / 2

            if home_rate < MIN_RATE or away_rate < MIN_RATE:
                continue

            candidates.append({
                "match_id": match.get("matchID"),
                "date": match_date(match),
                "league": league["name"],
                "home": team_name(match, "team1"),
                "away": team_name(match, "team2"),
                "home_rate": round(home_rate, 1),
                "away_rate": round(away_rate, 1),
                "combined_rate": round(combined, 1),
                "home_sample": home_count,
                "away_sample": away_count,
                "market": "First Half Over 0.5",
                "odds": None,
                "status": "pending"
            })

    candidates.sort(
        key=lambda item: item["combined_rate"],
        reverse=True
    )

    candidates = candidates[:MAX_MATCHES]

    print("Selected matches:", len(candidates))

    tracking = load_json("data/tracking.json", [])

    tracked_ids = {
        str(item["match_id"])
        for item in tracking
    }

    for item in candidates:
        match_id = str(item["match_id"])

        if match_id not in tracked_ids and len(tracking) < MAX_TRACKED:
            tracking.append(item)
            tracked_ids.add(match_id)

    for item in tracking:
        if item.get("status") != "pending":
            continue

        match = all_matches_by_id.get(str(item["match_id"]))

        if not match or not match.get("matchIsFinished"):
            continue

        score = get_halftime_score(match, halftime_ids)

        if score is None:
            continue

        item["halftime_score"] = f"{score[0]}-{score[1]}"
        item["status"] = (
            "won" if score[0] + score[1] >= 1 else "lost"
        )

    wins = sum(1 for item in tracking if item["status"] == "won")
    losses = sum(1 for item in tracking if item["status"] == "lost")
    completed = wins + losses

    summary = {
        "date": today,
        "market": "First Half Over 0.5",
        "minimum_historical_rate": MIN_RATE,
        "history_matches_per_team": MAX_HISTORY,
        "maximum_daily_matches": MAX_MATCHES,
        "candidates": candidates,
        "tracking": {
            "total_selections": len(tracking),
            "completed": completed,
            "wins": wins,
            "losses": losses,
            "win_rate": round(wins / completed * 100, 1)
            if completed else None
        },
        "notice": (
            "Historical frequency is not a calibrated prediction. "
            "OpenLigaDB does not provide betting odds."
        )
    }

    save_json("data/analysis.json", summary)
    save_json("data/tracking.json", tracking)

    print("Analysis completed:", len(candidates))
    print("Tracking completed:", completed)
    print("Tracking wins:", wins)
    print("Tracking losses:", losses)


if __name__ == "__main__":
    main()
