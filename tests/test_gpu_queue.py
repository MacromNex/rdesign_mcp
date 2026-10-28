from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_job_manager_has_no_bare_python():
    source = (ROOT / "src/jobs/manager.py").read_text()
    assert '["python"' not in source
    assert '["python3"' not in source


def test_gpu_wrapper_is_explicitly_documented():
    source = (ROOT / "README.md").read_text()
    assert "/data1024/macromnex/runtime/gpu/with_gpu.py" in source


def test_job_manager_supports_scheduler_wrapping():
    source = (ROOT / "src/jobs/manager.py").read_text()
    assert "use_gpu_scheduler" in source
    assert '"--profile"' in source
    assert '"--device"' in source


def test_no_tracked_environment_or_large_artifact():
    tracked = (ROOT / ".gitignore").read_text()
    assert "env/" in tracked
    assert "repo/" in tracked
