"""Write the public status of an automated model-training run."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "worker" / "trained-model.js"
STATUS_PATH = ROOT / "frontend" / "public" / "model-training-status.json"
REPORT_PATH = ROOT / "data" / "espn_history" / "collection-report.json"
PLAYER_REPORT_PATH = ROOT / "frontend" / "public" / "player-model-validation.json"
MODEL_PREFIX = "export const TRAINED_MODEL = "


def load_exported_model() -> dict[str, object]:
    source = MODEL_PATH.read_text(encoding="utf-8")
    if not source.startswith(MODEL_PREFIX):
        raise ValueError(f"Unexpected trained-model export format: {MODEL_PATH}")
    model = json.loads(source[len(MODEL_PREFIX):].strip().removesuffix(";"))
    if not isinstance(model, dict):
        raise ValueError(f"Trained model payload is not an object: {MODEL_PATH}")
    return model


def load_collection_report() -> dict[str, object] | None:
    if not REPORT_PATH.exists():
        return None
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError(f"ESPN collection report is not an object: {REPORT_PATH}")
    return report


def load_player_validation_report() -> dict[str, object] | None:
    if not PLAYER_REPORT_PATH.exists():
        return None
    report = json.loads(PLAYER_REPORT_PATH.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError(f"Player validation report is not an object: {PLAYER_REPORT_PATH}")
    evaluation = report.get("evaluation")
    if not isinstance(evaluation, dict):
        raise ValueError(f"Player validation report has no evaluation: {PLAYER_REPORT_PATH}")
    return report


def build_training_status(
    outcome: str,
    model: dict[str, object] | None = None,
    collection_report: dict[str, object] | None = None,
    snapshot_outcome: str = "skipped",
    player_report: dict[str, object] | None = None,
) -> dict[str, object]:
    if outcome not in {"success", "failure"}:
        raise ValueError(f"Unsupported training outcome: {outcome}")
    if snapshot_outcome not in {"success", "failure", "skipped"}:
        raise ValueError(f"Unsupported snapshot collection outcome: {snapshot_outcome}")

    succeeded = outcome == "success"
    if succeeded and model is None:
        raise ValueError("A successful training status requires model metadata.")

    version = model.get("version") if succeeded and model else None
    data_through = model.get("data_through") if succeeded and model else None
    training_matches = model.get("training_matches") if succeeded and model else None
    if succeeded and (
        not isinstance(version, str)
        or not isinstance(data_through, str)
        or not isinstance(training_matches, int)
    ):
        raise ValueError("The exported model is missing required status metadata.")
    model_validation = model.get("validation") if succeeded and model else None
    if succeeded and not isinstance(model_validation, dict):
        raise ValueError("The exported model is missing validation metrics.")

    data_collection = None
    if collection_report is not None:
        failed_scoreboards = collection_report.get("failed_scoreboards", [])
        if not isinstance(failed_scoreboards, list):
            raise ValueError("The ESPN collection report has invalid scoreboard failures.")
        data_collection = {
            "calendar_years": collection_report.get("calendar_years", []),
            "refreshed_calendar_years": collection_report.get(
                "refreshed_calendar_years",
                [],
            ),
            "training_seasons": (
                model.get("training_seasons", [])
                if succeeded and model
                else collection_report.get("training_seasons", [])
            ),
            "failed_scoreboards": len(failed_scoreboards),
            "completed_matches_by_season": collection_report.get(
                "completed_matches_by_season",
                {},
            ),
        }

    player_validation = None
    if snapshot_outcome == "success":
        if player_report is None:
            raise ValueError("Successful snapshot collection requires its validation report.")
        evaluation = player_report.get("evaluation")
        if not isinstance(evaluation, dict):
            raise ValueError("The player validation report has no evaluation.")
        player_validation = {
            "generated_at": player_report.get("generated_at"),
            "upcoming_fixtures_scanned": player_report.get("upcoming_fixtures_scanned"),
            "pre_match_snapshots_written": player_report.get("pre_match_snapshots_written"),
            "completed_snapshots_updated": player_report.get("completed_snapshots_updated"),
            "collection_errors": player_report.get("collection_errors"),
            "evaluation": evaluation,
        }

    return {
        "status": "success" if succeeded else "failure",
        "completed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_version": version,
        "data_through": data_through,
        "training_matches": training_matches,
        "model_validation": model_validation,
        "snapshot_collection_status": snapshot_outcome,
        "player_validation": player_validation,
        "data_collection": data_collection,
        "message": (
            "Entraînement terminé."
            if succeeded
            else "Échec de l’entraînement. Consultez le journal GitHub Actions."
        ),
    }


def write_training_status(status: dict[str, object]) -> None:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = STATUS_PATH.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(STATUS_PATH)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outcome", required=True, choices=("success", "failure"))
    parser.add_argument(
        "--snapshot-outcome",
        required=True,
        choices=("success", "failure", "skipped"),
    )
    args = parser.parse_args()

    model = load_exported_model() if args.outcome == "success" else None
    player_report = (
        load_player_validation_report()
        if args.snapshot_outcome == "success"
        else None
    )
    write_training_status(
        build_training_status(
            args.outcome,
            model,
            load_collection_report(),
            args.snapshot_outcome,
            player_report,
        )
    )


if __name__ == "__main__":
    main()
