from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_cpu_job_does_not_use_gpu_scheduler(tmp_path):
    from jobs.manager import JobManager

    runner = tmp_path / "ok.py"
    runner.write_text("print('ok')\n")
    manager = JobManager(tmp_path / "jobs")
    submitted = manager.submit_job(
        str(runner), {}, "cpu", python_executable=sys.executable,
        use_gpu_scheduler=False,
    )
    job_id = submitted["job_id"]
    for _ in range(50):
        status = manager.get_job_status(job_id)["status"]
        if status in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert status == "completed"


def test_gpu_job_command_is_scheduler_wrapped(tmp_path, monkeypatch):
    from jobs.manager import JobManager

    recorded = tmp_path / "command.txt"
    scheduler = tmp_path / "with_gpu.py"
    scheduler.write_text(
        "import json,sys,pathlib\n"
        f"pathlib.Path({str(recorded)!r}).write_text(json.dumps(sys.argv[1:]))\n"
    )
    monkeypatch.setenv("RDESIGN_GPU_SCHEDULER", str(scheduler))
    monkeypatch.setenv("RDESIGN_GPU_PROFILE", "rdesign_mcp")
    runner = tmp_path / "ok.py"
    runner.write_text("print('ok')\n")
    manager = JobManager(tmp_path / "jobs")
    submitted = manager.submit_job(
        str(runner), {}, "gpu", python_executable=sys.executable,
        use_gpu_scheduler=True, gpu_device=0, priority="P1",
    )
    job_id = submitted["job_id"]
    for _ in range(50):
        status = manager.get_job_status(job_id)["status"]
        if status in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert recorded.is_file(), manager.get_job_log(job_id, 0)
    assert '"run"' in recorded.read_text()
    assert '"--profile"' in recorded.read_text()
    assert '"--device"' in recorded.read_text()
