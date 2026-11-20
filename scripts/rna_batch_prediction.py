#!/usr/bin/env python3
"""Run multiple independent RNA sequence predictions in one background job."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

def _load_specs(path: str) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text())
    if not isinstance(payload, list) or not payload:
        raise ValueError("specs file must contain a non-empty JSON list")
    specs = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("pdb_file"):
            raise ValueError("each batch item must contain pdb_file")
        specs.append(
            {
                "pdb_file": str(item["pdb_file"]),
                "ss_file": str(item["ss_file"]) if item.get("ss_file") else None,
            }
        )
    return specs


def _run_design(**kwargs: Any) -> dict[str, Any]:
    from rna_sequence_design import run_rna_sequence_design

    return run_rna_sequence_design(**kwargs)


def run_batch_rna_prediction(
    *,
    specs_file: str,
    checkpoint_path: str,
    output_dir: str,
    config: dict[str, Any] | None = None,
    device: str = "cpu",
    batch_size: int = 1,
    temperature: float = 1.0,
    apply_ss_constraints: bool = True,
) -> dict[str, Any]:
    specs = _load_specs(specs_file)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    items = []
    total_structures = 0
    failures = []
    for index, spec in enumerate(specs, 1):
        pdb_file = spec["pdb_file"]
        output_file = root / f"prediction_{index}_{Path(pdb_file).stem}.json"
        try:
            item_config = dict(config or {})
            item_config["ss_temp"] = temperature
            result = _run_design(
                data_root=None,
                checkpoint_path=checkpoint_path,
                output_file=str(output_file),
                config=item_config,
                device=device,
                batch_size=batch_size,
                pdb_file=pdb_file,
                ss_file=spec["ss_file"],
                apply_ss_constraints=apply_ss_constraints,
            )
            count = int(result.get("summary", {}).get("num_structures", 0))
            total_structures += count
            items.append(
                {
                    "pdb_file": pdb_file,
                    "ss_file": spec["ss_file"],
                    "output_file": str(output_file),
                    "status": "success",
                    "num_structures": count,
                }
            )
        except Exception as exc:
            failures.append({"pdb_file": pdb_file, "error": str(exc)})
            items.append(
                {
                    "pdb_file": pdb_file,
                    "ss_file": spec["ss_file"],
                    "output_file": None,
                    "status": "failed",
                    "error": str(exc),
                }
            )
    summary = {
        "processed_count": len(items),
        "successful_count": len(items) - len(failures),
        "failed_count": len(failures),
        "num_structures": total_structures,
        "failures": failures,
        "items": items,
    }
    summary_file = root / "batch_summary.json"
    summary_file.write_text(json.dumps(summary, indent=2))
    return {"summary": summary, "output_file": str(summary_file)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-file", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--no-ss", action="store_true")
    args = parser.parse_args()

    config = None
    if args.config:
        config = json.loads(Path(args.config).read_text())
    result = run_batch_rna_prediction(
        specs_file=args.specs_file,
        checkpoint_path=args.checkpoint,
        output_dir=args.output,
        config=config,
        device=args.device,
        batch_size=args.batch_size,
        temperature=args.temperature,
        apply_ss_constraints=not args.no_ss,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["summary"]["failed_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
