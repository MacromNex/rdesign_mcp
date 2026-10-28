"""Failure-first contract regressions for the audited P0/P1 defects.

These tests pin behavior at public boundaries. The model-backed tests run only
when RDESIGN_MODEL_PYTHON is supplied by the audit harness.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import time
import uuid
from pathlib import Path

import pytest


def run_py(python: str, code: str, cwd: Path, timeout: int = 60):
    env = {**os.environ, "PYTHONPATH": str(cwd / "scripts")}
    return subprocess.run(
        [python, "-c", textwrap.dedent(code)],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def test_internal_tools_are_plain_callables(project_root: Path):
    sys.path.insert(0, str(project_root / "src"))
    from tools.rdesign import validate_rna_structure

    assert callable(validate_rna_structure)
    result = validate_rna_structure(str(project_root / "examples" / "data" / "sample.pdb"))
    assert result["status"] == "success"
    assert result["atom_count"] > 0


def test_pdb_validation_rejects_protein_and_accepts_rna(project_root: Path, tmp_path: Path):
    from lib.rdesign_core import validate_pdb_rna as validate_rna_structure

    protein = tmp_path / "protein.pdb"
    protein.write_text(
        "ATOM      1  N   ALA A   1      20.154  16.967   4.339  1.00 11.99           N\n"
        "ATOM      2  CA  ALA A   1      18.774  17.368   3.911  1.00 12.57           C\n"
        "END\n"
    )
    incomplete = tmp_path / "incomplete.pdb"
    incomplete.write_text(
        "ATOM      1  C1'  G C   1      43.988  20.056 -15.630  1.00 77.54           C\n"
        "END\n"
    )
    rejected = validate_rna_structure(str(incomplete))
    assert rejected["status"] == "error"
    assert rejected["is_valid"] is False
    protein_rejected = validate_rna_structure(str(protein))
    assert protein_rejected["status"] == "error"
    assert protein_rejected["is_valid"] is False

    accepted = validate_rna_structure(str(project_root / "examples" / "data" / "sample.pdb"))
    assert accepted["status"] == "success"
    assert accepted["is_valid"] is True


def test_read_dot_bracket_supports_text_and_npy(tmp_path: Path):
    np = pytest.importorskip("numpy")
    from tools.rdesign import load_secondary_structure

    text_path = tmp_path / "structure.ss"
    text_path.write_text("((..))\n")
    assert load_secondary_structure(str(text_path)) == "((..))"

    npy_path = tmp_path / "structure.npy"
    np.save(npy_path, np.array("((..))"))
    assert load_secondary_structure(str(npy_path)) == "((..))"


def test_no_ss_does_not_apply_constraints():
    torch = pytest.importorskip("torch")
    from lib.rdesign_core import apply_secondary_structure_constraints

    log_probs = torch.log_softmax(torch.zeros(4, 4), dim=-1)
    sharpened, pairs = apply_secondary_structure_constraints(
        log_probs,
        ss_pos=torch.tensor([1, 1, 0, 0]),
        ss_pair=[(0, 1)],
        mask=torch.ones(4),
        config={"ss_temp": 0.5},
        apply=False,
    )
    assert pairs == 0
    assert torch.equal(sharpened, log_probs)


def test_with_ss_corrects_a_violated_pair():
    torch = pytest.importorskip("torch")
    from lib.rdesign_core import apply_secondary_structure_constraints

    logits = torch.full((2, 4), -10.0)
    logits[0, 0] = 10.0  # A
    logits[1, 3] = 10.0  # G, incompatible with A
    log_probs = torch.log_softmax(logits, dim=-1)
    corrected, pairs = apply_secondary_structure_constraints(
        log_probs,
        ss_pos=torch.tensor([1, 1]),
        ss_pair=[(0, 1)],
        mask=torch.ones(2),
        config={"ss_temp": 1.0},
        apply=True,
    )
    assert pairs == 1
    predicted = corrected.argmax(dim=-1).tolist()
    assert tuple(predicted) in {(0, 1), (1, 0), (2, 3), (3, 2)}


def test_flat_config_loader_applies_nested_presets(project_root: Path, tmp_path: Path):
    from tools.rdesign import load_flat_config

    cfg = load_flat_config(
        project_root / "configs" / "cpu_only.json",
        project_root / "configs",
    )
    assert cfg["device"] == "cpu"
    assert cfg["batch_size"] == 1

    fast = load_flat_config(project_root / "configs" / "fast_eval.json", project_root / "configs")
    assert fast["batch_size"] == 4


def test_safe_pickle_loader_rejects_untrusted_file(tmp_path: Path):
    import pickle
    from tools.rdesign import safe_load_pickle

    marker = tmp_path / "PICKLE_EXECUTED"
    class Probe:
        def __reduce__(self):
            return (os.system, (f"touch {marker}",))
    payload = tmp_path / "evil.pt"
    payload.write_bytes(pickle.dumps(Probe()))
    with pytest.raises(ValueError):
        safe_load_pickle(payload, trusted_root=tmp_path, allowed_sha256=set())
    assert not marker.exists()


def test_job_id_validation_rejects_traversal(project_root: Path, tmp_path: Path):
    sys.path.insert(0, str(project_root / "src"))
    from jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    for bad in ("../job", ".", "..", "a/b", ""):
        assert manager.validate_job_id(bad) is False
        result = manager.get_job_status(bad)
        assert result["status"] == "error"
        assert result["error"] == "Invalid job id"
    assert manager.validate_job_id("abcd1234") is True


def test_job_result_supports_manifest_and_nested_json(project_root: Path, tmp_path: Path):
    sys.path.insert(0, str(project_root / "src"))
    from jobs.manager import JobManager, JobStatus

    # Result retrieval is intentionally bounded to /data1024, so the fixture
    # must live on the trusted volume rather than pytest's /tmp directory.
    job_root = Path("/data1024/macromnex/tmp/rdesign_mcp") / f"job-result-{uuid.uuid4().hex}"
    manager = JobManager(job_root / "jobs")
    job_dir = manager.jobs_dir / "abcd1234"
    job_dir.mkdir(parents=True)
    (job_dir / "metadata.json").write_text(json.dumps({"job_id": "abcd1234", "status": JobStatus.COMPLETED.value}))
    nested = job_dir / "output"
    nested.mkdir()
    (nested / "evaluation_results.json").write_text(json.dumps({"summary": {"mean_recovery": 0.5}}))
    (job_dir / "result-manifest.json").write_text(json.dumps({"files": ["output/evaluation_results.json"]}))
    result = manager.get_job_result("abcd1234")
    assert result["status"] == "success"
    assert result["result"]["summary"]["mean_recovery"] == 0.5


def test_cancel_is_stable_and_reported_as_cancelled(project_root: Path, tmp_path: Path):
    sys.path.insert(0, str(project_root / "src"))
    from jobs.manager import JobManager, JobStatus

    manager = JobManager(tmp_path / "jobs")
    script = tmp_path / "sleep.py"
    script.write_text("import time\nprint('started', flush=True)\ntime.sleep(30)\n")
    submitted = manager.submit_job(
        script_path=str(script),
        args={},
        job_name="cancel-test",
        python_executable=sys.executable,
    )
    job_id = submitted["job_id"]
    deadline = time.time() + 5
    while time.time() < deadline:
        status = manager.get_job_status(job_id)
        if status.get("status") == JobStatus.RUNNING.value:
            break
        time.sleep(0.05)
    assert manager.cancel_job(job_id)["status"] == "success"
    final = manager.get_job_status(job_id)
    assert final["status"] == JobStatus.CANCELLED.value
    assert manager.get_job_result(job_id)["status"] == "error"


def test_cli_exposes_requested_structure_arguments(model_env: Path, project_root: Path):
    runtime_root = Path(os.environ.get("RDESIGN_RUNTIME_ROOT", "/data1024/macromnex/runtime/rdesign_mcp"))
    result = subprocess.run(
        [str(model_env), str(runtime_root / "work-fix/scripts/rna_sequence_design.py"), "--help"],
        cwd=runtime_root / "work-fix",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0
    for flag in ("--pdb", "--ss", "--no-ss", "--temperature", "--output"):
        assert flag in result.stdout


@pytest.mark.model
def test_single_pdb_design_uses_requested_structure(model_env: Path, project_root: Path, tmp_path: Path):
    checkpoint = Path(os.environ["RDESIGN_CHECKPOINT"])
    runtime_root = Path(os.environ.get("RDESIGN_RUNTIME_ROOT", "/data1024/macromnex/runtime/rdesign_mcp"))
    result = subprocess.run(
        [
            str(model_env),
            str(runtime_root / "work-fix/scripts/rna_sequence_design.py"),
            "--pdb", str(project_root / "examples/data/sample.pdb"),
            "--no-ss",
            "--checkpoint", str(checkpoint),
            "--output", str(tmp_path / "single.json"),
            "--device", "cpu",
        ],
        cwd=runtime_root / "work-fix",
        capture_output=True,
        text=True,
        timeout=180,
        env={**os.environ, "PYTHONPATH": str(runtime_root / "work-fix/scripts")},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout
    assert (tmp_path / "single.json").is_file()


@pytest.mark.model
def test_single_pdb_design_rejects_missing_pdb(model_env: Path, project_root: Path, tmp_path: Path):
    checkpoint = Path(os.environ["RDESIGN_CHECKPOINT"])
    runtime_root = Path(os.environ.get("RDESIGN_RUNTIME_ROOT", "/data1024/macromnex/runtime/rdesign_mcp"))
    result = subprocess.run(
        [
            str(model_env),
            str(runtime_root / "work-fix/scripts/rna_sequence_design.py"),
            "--pdb", str(tmp_path / "missing.pdb"),
            "--no-ss",
            "--checkpoint", str(checkpoint),
            "--device", "cpu",
        ],
        cwd=runtime_root / "work-fix",
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "PYTHONPATH": str(runtime_root / "work-fix/scripts")},
    )
    assert result.returncode != 0
    assert "not found" in result.stderr.lower()


def test_stale_running_job_is_reconciled(project_root: Path):
    sys.path.insert(0, str(project_root / "src"))
    from jobs.manager import JobManager, JobStatus

    job_root = Path("/data1024/macromnex/tmp/rdesign_mcp") / f"stale-{uuid.uuid4().hex}"
    jobs = job_root / "jobs"
    job_dir = jobs / "abcd1234"
    job_dir.mkdir(parents=True)
    (job_dir / "metadata.json").write_text(
        json.dumps({"job_id": "abcd1234", "status": JobStatus.RUNNING.value})
    )
    manager = JobManager(jobs)
    status = manager.get_job_status("abcd1234")
    assert status["status"] == JobStatus.FAILED.value
    assert "restarted" in status["error"]
