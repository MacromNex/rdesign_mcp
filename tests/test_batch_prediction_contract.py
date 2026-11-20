"""Regression tests for the documented multi-file prediction contract."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def test_submit_batch_prediction_accepts_multiple_inputs(monkeypatch, tmp_path):
    import server

    captured = {}

    class Manager:
        def submit_job(self, **kwargs):
            captured.update(kwargs)
            return {"status": "submitted", "job_id": "batch123"}

    monkeypatch.setattr(server, "job_manager", Manager())
    monkeypatch.setattr(server, "resolve_model_python", lambda: sys.executable)
    output = tmp_path / "out"
    result = server.submit_batch_rna_prediction.fn(
        input_files=["/tmp/a.pdb", "/tmp/b.pdb"],
        prediction_type="no_ss",
        output_dir=str(output),
        device=-1,
    )

    assert result["status"] == "submitted"
    assert result["job_id"] == "batch123"
    assert Path(captured["script_path"]).name == "rna_batch_prediction.py"
    specs_path = Path(captured["args"]["specs-file"])
    specs = json.loads(specs_path.read_text())
    assert [item["pdb_file"] for item in specs] == ["/tmp/a.pdb", "/tmp/b.pdb"]


def test_batch_wrapper_runs_each_file_and_writes_summary(tmp_path, monkeypatch):
    import rna_batch_prediction
    from rna_batch_prediction import run_batch_rna_prediction

    calls = []

    def fake_design(**kwargs):
        calls.append(kwargs)
        output_file = Path(kwargs["output_file"])
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(
            json.dumps(
                {
                    "results": [
                        {
                            "structure_name": Path(kwargs["pdb_file"]).stem,
                            "predicted_sequence": "ACGU",
                            "recovery": 1.0,
                        }
                    ],
                    "summary": {"num_structures": 1},
                }
            )
        )
        return {
            "output_file": str(output_file),
            "summary": {"num_structures": 1},
        }

    monkeypatch.setattr(rna_batch_prediction, "_run_design", fake_design)
    first = tmp_path / "a.pdb"
    second = tmp_path / "b.pdb"
    first.write_text("PDB-A")
    second.write_text("PDB-B")
    specs = tmp_path / "specs.json"
    specs.write_text(
        json.dumps(
            [
                {"pdb_file": str(first), "ss_file": None},
                {"pdb_file": str(second), "ss_file": None},
            ]
        )
    )

    result = run_batch_rna_prediction(
        specs_file=str(specs),
        checkpoint_path="checkpoint.pth",
        output_dir=str(tmp_path / "results"),
        apply_ss_constraints=False,
        device="cpu",
    )

    assert len(calls) == 2
    assert result["summary"]["num_structures"] == 2
    summary = json.loads((tmp_path / "results" / "batch_summary.json").read_text())
    assert summary["processed_count"] == 2
    assert [item["pdb_file"] for item in summary["items"]] == [
        str(first),
        str(second),
    ]
