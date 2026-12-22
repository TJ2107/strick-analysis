"""Write the public status of an automated model-training run."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "worker" / "trained-model.js"
STATUS_PATH = ROOT / "frontend" / "public" / "model-training-status.json"
MODEL_PREFIX = "export const TRAINED_MODEL = "


def load_exported_model() -> dict[str, object]:
    source = MODEL_PATH.read_text(encoding="utf-8")
    if not source.startswith(MODEL_PREFIX):
        raise ValueError(f"Unexpected trained-model export format: {MODEL_PATH}")
    model = json.loads(source[len(MODEL_PREFIX):].strip().removesuffix(";"))
    if not isinstance(model, dict):
        raise ValueError(f"Trained model payload is not an object: {MODEL_PATH}")
    return model


def build_training_status(
    outcome: str,
    model: dict[str, object] | None = None,
) -> dict[str, object]:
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

    return {
        "status": "success" if succeeded else "failure",
        "completed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_version": version,
        "data_through": data_through,
        "training_matches": training_matches,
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
    parser.add_argument("--outcome", required=True)
    args = parser.parse_args()

    model = load_exported_model() if args.outcome == "success" else None
    write_training_status(build_training_status(args.outcome, model))


if __name__ == "__main__":
    main()
