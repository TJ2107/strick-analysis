"""HTTP API for the Strick Analysis web dashboard."""

import logging
import os
import tempfile
import threading
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config.settings import ANALYSIS_CONFIG
from modules.espn_model import analyze_espn_fixture, load_trained_model
from modules.played_matches_filter import PlayedMatchesFilter
from modules.real_data_provider import RealDataProvider


app = FastAPI(title="Strick Analysis API", version="1.0.0")
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "STRICK_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

_refresh_lock = threading.Lock()
_results_path = Path(ANALYSIS_CONFIG["csv_filename"])
_MATCH_HISTORY_LIMIT = 500
_NON_ARCHIVABLE_STATUSES = {"CANCELLED", "CANCELED", "POSTPONED"}


def _history_path() -> Path:
    suffix = _results_path.suffix or ".csv"
    return _results_path.with_name(f"{_results_path.stem}.history{suffix}")


def _read_match_file(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    try:
        dataframe = pd.read_csv(path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        logging.exception("Could not read saved match data from %s", path)
        raise HTTPException(status_code=500, detail="Impossible de lire les matchs enregistrés.") from exc

    records = dataframe.astype(object).where(pd.notna(dataframe), None).to_dict("records")
    return records


def _match_identity(match: dict[str, Any]) -> str:
    match_id = str(match.get("match_id") or "").strip()
    if match_id and match_id.lower() not in {"nan", "none"}:
        return match_id
    return "|".join(
        str(match.get(field) or "").strip().lower()
        for field in ("match_date", "league_id", "league", "home_team", "away_team")
    )


def _is_past_proposal(match: dict[str, Any], now: datetime | None = None) -> bool:
    status = str(match.get("status") or "").strip().upper().replace(" ", "_")
    if status in _NON_ARCHIVABLE_STATUSES:
        return False

    current_time = now or datetime.now().astimezone()
    kickoff_text = str(match.get("kickoff_utc") or "").strip()
    if kickoff_text:
        try:
            kickoff = datetime.fromisoformat(kickoff_text.replace("Z", "+00:00"))
        except ValueError:
            kickoff = None
        if kickoff is not None:
            if kickoff.tzinfo is None:
                kickoff = kickoff.astimezone()
            return kickoff <= current_time

    try:
        match_date = date.fromisoformat(str(match.get("match_date") or ""))
    except ValueError:
        return False
    if match_date < current_time.date():
        return True
    if match_date > current_time.date():
        return False

    try:
        match_time = time.fromisoformat(str(match.get("match_time") or ""))
    except ValueError:
        return False
    return match_time <= current_time.timetz().replace(tzinfo=None)


def _history_sort_key(match: dict[str, Any]) -> tuple[str, str]:
    kickoff = str(match.get("kickoff_utc") or "")
    return (kickoff or str(match.get("match_date") or ""), str(match.get("match_time") or ""))


def _merge_match_history(
    history: list[dict[str, Any]],
    matches: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_identity = {_match_identity(match): match for match in history}
    for match in matches:
        by_identity.setdefault(_match_identity(match), match)
    ordered = sorted(by_identity.values(), key=_history_sort_key)
    return ordered[-_MATCH_HISTORY_LIMIT:]


def _write_match_file(path: Path, matches: list[dict[str, Any]]) -> None:
    temporary_path = None
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix=f"{path.stem}-",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            pd.DataFrame(matches).to_csv(temporary_file, index=False)
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _archive_expired_results() -> None:
    saved_matches = _read_match_file(_results_path)
    expired = [match for match in saved_matches if _is_past_proposal(match)]
    if not expired:
        return

    history_path = _history_path()
    history = _read_match_file(history_path)
    known_matches = {_match_identity(match) for match in history}
    new_matches = [
        match for match in expired
        if _match_identity(match) not in known_matches
    ]
    if new_matches:
        _write_match_file(history_path, _merge_match_history(history, new_matches))


def _read_upcoming_results() -> list[dict[str, Any]]:
    return PlayedMatchesFilter().filter_out_played_matches(
        _read_match_file(_results_path)
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/matches")
def get_matches() -> dict[str, Any]:
    matches = _read_upcoming_results()
    last_updated = None
    if _results_path.exists():
        last_updated = datetime.fromtimestamp(_results_path.stat().st_mtime).isoformat(timespec="seconds")
    return {"matches": matches, "count": len(matches), "last_updated": last_updated}


@app.get("/api/matches/history")
def get_match_history() -> dict[str, Any]:
    with _refresh_lock:
        _archive_expired_results()
        history_path = _history_path()
        matches = _read_match_file(history_path)
        matches.sort(key=_history_sort_key, reverse=True)
        last_updated = None
        if history_path.exists():
            last_updated = datetime.fromtimestamp(
                history_path.stat().st_mtime
            ).isoformat(timespec="seconds")
    return {"matches": matches, "count": len(matches), "last_updated": last_updated}


@app.post("/api/matches/refresh")
def refresh_matches() -> dict[str, Any]:
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Une actualisation des matchs est déjà en cours.")

    try:
        _archive_expired_results()
        provider = RealDataProvider()
        matches = provider.expand_matches(100)
        upcoming_matches = PlayedMatchesFilter().filter_out_played_matches(matches)
        if not upcoming_matches:
            raise HTTPException(
                status_code=503,
                detail="Aucun match à venir n’a été trouvé. Réessayez plus tard.",
            )

        try:
            model = load_trained_model()
        except (OSError, ValueError) as exc:
            logging.exception("The trained ESPN model is missing or invalid")
            raise HTTPException(
                status_code=503,
                detail="Le modèle ESPN n’est pas disponible. Exécutez scripts\\train_espn_model.py.",
            ) from exc

        results = [analyze_espn_fixture(match, model) for match in upcoming_matches]
        results = PlayedMatchesFilter().filter_out_played_matches(results)
        if not results:
            raise HTTPException(
                status_code=503,
                detail="Les matchs ont été récupérés, mais aucune analyse n’a pu être produite.",
            )

        _write_match_file(_results_path, results)
        logging.info("Saved %s upcoming web analyses to %s", len(results), _results_path)

        return {
            "matches": results,
            "count": len(results),
            "last_updated": datetime.now().isoformat(timespec="seconds"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        logging.exception("Match refresh failed")
        raise HTTPException(
            status_code=502,
            detail="Impossible de récupérer ou d’analyser les matchs. Vérifiez la connexion puis réessayez.",
        ) from exc
    finally:
        _refresh_lock.release()
