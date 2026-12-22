"""HTTP API for the Strick Analysis web dashboard."""

import logging
import os
import tempfile
import threading
from datetime import datetime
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


def _read_upcoming_results() -> list[dict[str, Any]]:
    if not _results_path.exists():
        return []

    try:
        dataframe = pd.read_csv(_results_path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        logging.exception("Could not read the saved match results")
        raise HTTPException(status_code=500, detail="Impossible de lire les résultats enregistrés.") from exc

    records = dataframe.astype(object).where(pd.notna(dataframe), None).to_dict("records")
    return PlayedMatchesFilter().filter_out_played_matches(records)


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


@app.post("/api/matches/refresh")
def refresh_matches() -> dict[str, Any]:
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Une actualisation des matchs est déjà en cours.")

    temporary_path = None
    try:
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

        _results_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix="strick-results-",
            dir=_results_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            pd.DataFrame(results).to_csv(temporary_file, index=False)

        os.replace(temporary_path, _results_path)
        temporary_path = None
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
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        _refresh_lock.release()
