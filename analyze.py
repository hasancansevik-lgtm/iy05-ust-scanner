
import json
import os
import time
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_URL = "https://api.openligadb.de"

SEASONS = [2026, 2025, 2024, 2023, 2022]
MAX_HISTORY = 30
MAX_MATCHES = 10
MIN_RATE = 85
MAX_TRACKED = 100

ISTANBUL = ZoneInfo("Europe/Istanbul")


def api_get(path):
    url = BASE_URL + path
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "iy05-ust-scanner/2.0"}
    )

    time.sleep(1.1)

    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                request, timeout=40
            ) as response:
                return json.loads(
                    response.read().decode("utf-8")
                )
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < 2:
                time.sleep(10)
                continue
            print("HTTP ERROR:", error.code, url)
            return []
        except Exception as error:
            print("REQUEST ERROR:", error)
            return []

    return []


def get_available_leagues(season):
    data = api_get(f"/getavailableleagues/{season}")
    return data if isinstance(data, list) else []


def get_match_data(shortcut, season):
    try:
        encoded = urllib.parse.quote(
            str(shortcut), safe=""
        )
        data = api_get(
            f"/getmatchdata/{encoded}/{season}"
        )
        return data if isinstance(data, list) else []
    except Exception as error:
        print("MATCH DATA ERROR:", shortcut, season, error)
        return []


def get_halftime_ids():
    data = api_get("/getresulttypes")

    if not isinstance(data, list):
        return set()

    return {
        str(item["id"])
        for item in data
        if item.get("kind") == "HalfTime"
        and item.get("id") is not None
    }


def get_halftime_score(match, halftime_ids):
    for result in match.get("matchResults") or []:
        kind = result.get("resultTypeKind")
        result_id = str(result.get("resultTypeID", ""))

        if kind == "HalfTime" or result_id in halftime_ids:
            home = result.get("pointsTeam1")
            away = result.get("pointsTeam2")

            if home is not None and away is not None:
                return int(home), int(away)

    return None


def get_match_date(match):
    value = match.get("matchDateTime")

    if not value:
        return ""

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=ISTANBUL)

        return parsed.astimezone(ISTANBUL).date().isoformat()

    except (ValueError, TypeError):
        return str(value)[:10]


def get_team_id(match, side):
    return (match.get(side) or {}).get("teamInfoId")


def get_team_name(match, side):
    return (
        (match.get(side) or {}).get("teamName")
        or "Unknown"
    )


def calculate_rate(matches, selected_team_id, halftime_ids):
    history = []

    for match in matches:
        if not match.get("matchIsFinished"):
            continue

        if selected_team_id not in [
            get_team_id(match, "team1"),
            get_team_id(match, "team2")
        ]:
            continue

        score = get_halftime_score(match, halftime_ids)

        if score is None:
            continue

        history.append({
            "date": get_match_date(match),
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
        if sum(item["score"]) >= 1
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
    today = datetime.now(ISTANBUL).date().isoformat()

    print("Scanner date:", today)

    halftime_ids = get_halftime_ids()

    if not halftime_ids:
        print("WARNING: HalfTime IDs unavailable.")

    league_matches = {}
    all_matches = {}

    for season in SEASONS:
        print("Loading leagues:", season)

        leagues = get_available_leagues(season)

        print("Leagues returned:", len(leagues))

        for league in leagues:
            shortcut = league.get("leagueShortcut")
            season_value = league.get("leagueSeason", season)
            name = league.get("leagueName") or "Unknown"

            if not shortcut:
                continue

            key = str(shortcut)

            if key not in league_matches:
                league_matches[key] = {
                    "name": name,
                    "matches": []
                }

            matches = get_match_data(
                shortcut, season_value
            )

            league_matches[key]["matches"].extend(matches)

            for match in matches:
                match_id = match.get("matchID")

                if match_id is not None:
                    all_matches[str(match_id)] = match

    print("Leagues found:", len(league_matches))
    print("Total fixtures:", len(all_matches))

    candidates = []

    for shortcut, league in league_matches.items():
        matches = league["matches"]

        for match in matches:
            if get_match_date(match) != today:
                continue

            home_id = get_team_id(match, "team1")
            away_id = get_team_id(match, "team2")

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
                "date": today,
                "league": league["name"],
                "home": get_team_name(match, "team1"),
                "away": get_team_name(match, "team2"),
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

        if (
            match_id not in tracked_ids
            and len(tracking) < MAX_TRACKED
        ):
            tracking.append(item)
            tracked_ids.add(match_id)

    for item in tracking:
        if item.get("status") != "pending":
            continue

        match = all_matches.get(str(item["match_id"]))

        if not match or not match.get("matchIsFinished"):
            continue

        score = get_halftime_score(match, halftime_ids)

        if score is None:
            continue

        item["halftime_score"] = (
            f"{score[0]}-{score[1]}"
        )

        item["status"] = (
            "won" if sum(score) >= 1 else "lost"
        )

    wins = sum(
        1 for item in tracking
        if item.get("status") == "won"
    )

    losses = sum(
        1 for item in tracking
        if item.get("status") == "lost"
    )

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
            "win_rate": round(
                wins / completed * 100, 1
            ) if completed else None
        },
        "notice": (
            "Historical frequency is not a calibrated "
            "prediction. OpenLigaDB does not provide "
            "betting odds."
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
