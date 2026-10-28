"""Job management for long-running tasks."""

import uuid
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from loguru import logger

SAFE_JOB_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobManager:
    """Manages asynchronous job execution."""

    def __init__(self, jobs_dir: Path = None):
        self.jobs_dir = jobs_dir or Path(__file__).parent.parent.parent / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._running_jobs: Dict[str, subprocess.Popen] = {}
        self._cancelled_jobs: set[str] = set()
        self._metadata_lock = threading.RLock()
        self._recover_stale_jobs()

    def _recover_stale_jobs(self) -> None:
        """Convert jobs persisted as running before a server restart to failed."""
        for job_dir in self.jobs_dir.iterdir():
            if not job_dir.is_dir():
                continue
            metadata = self._load_metadata(job_dir.name)
            if metadata and metadata.get("status") == JobStatus.RUNNING.value:
                metadata["status"] = JobStatus.FAILED.value
                metadata["completed_at"] = datetime.now().isoformat()
                metadata["error"] = "Server restarted before job completed"
                self._save_metadata(job_dir.name, metadata)

    def validate_job_id(self, job_id: str) -> bool:
        return bool(isinstance(job_id, str) and SAFE_JOB_ID.fullmatch(job_id))

    def _job_dir(self, job_id: str) -> Path:
        if not self.validate_job_id(job_id):
            raise ValueError(f"Invalid job id: {job_id!r}")
        path = (self.jobs_dir / job_id).resolve()
        path.relative_to(self.jobs_dir.resolve())
        return path

    def submit_job(
        self,
        script_path: str,
        args: Dict[str, Any],
        job_name: str = None,
        python_executable: Optional[str] = None,
        use_gpu_scheduler: bool = False,
        gpu_device: int = 0,
        priority: str = "P1",
        timeout_seconds: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Submit a new job for background execution.

        Args:
            script_path: Path to the script to run
            args: Arguments to pass to the script
            job_name: Optional name for the job

        Returns:
            Dict with job_id and status
        """
        job_id = str(uuid.uuid4())[:8]
        job_dir = self._job_dir(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)

        # Save job metadata
        metadata = {
            "job_id": job_id,
            "job_name": job_name or f"job_{job_id}",
            "script": script_path,
            "args": args,
            "python_executable": python_executable,
            "gpu_scheduler": use_gpu_scheduler,
            "gpu_device": gpu_device if use_gpu_scheduler else None,
            "priority": priority if use_gpu_scheduler else None,
            "status": JobStatus.PENDING.value,
            "submitted_at": datetime.now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "error": None
        }

        self._save_metadata(job_id, metadata)

        # Start job in background
        self._start_job(
            job_id,
            script_path,
            args,
            job_dir,
            python_executable,
            use_gpu_scheduler=use_gpu_scheduler,
            gpu_device=gpu_device,
            priority=priority,
            timeout_seconds=timeout_seconds,
        )

        return {
            "status": "submitted",
            "job_id": job_id,
            "message": f"Job submitted. Use get_job_status('{job_id}') to check progress."
        }

    def _start_job(
        self,
        job_id: str,
        script_path: str,
        args: Dict,
        job_dir: Path,
        python_executable: Optional[str],
        *,
        use_gpu_scheduler: bool,
        gpu_device: int,
        priority: str,
        timeout_seconds: Optional[int],
    ):
        """Start job execution in background thread."""
        def run_job():
            metadata = self._load_metadata(job_id)
            metadata["status"] = JobStatus.RUNNING.value
            metadata["started_at"] = datetime.now().isoformat()
            self._save_metadata(job_id, metadata)

            try:
                # Build command
                interpreter = python_executable or os.environ.get("RDESIGN_MODEL_PYTHON")
                if not interpreter:
                    raise RuntimeError(
                        "RDESIGN_MODEL_PYTHON must point to the isolated model interpreter"
                    )
                cmd: list[str] = [interpreter, script_path]
                for key, value in args.items():
                    if value is True:
                        cmd.append(f"--{key}")
                    elif value is not None:
                        cmd.extend([f"--{key}", str(value)])

                # Set output paths
                output_path: Path | None = None
                if "output" in args and args["output"] is not None:
                    output_path = Path(str(args["output"])).expanduser().resolve()
                else:
                    cmd.extend(["--output", str(job_dir)])
                    output_path = job_dir

                if use_gpu_scheduler:
                    scheduler = Path(
                        os.environ.get(
                            "RDESIGN_GPU_SCHEDULER",
                            "/data1024/macromnex/runtime/gpu/with_gpu.py",
                        )
                    )
                    profile = os.environ.get("RDESIGN_GPU_PROFILE", "rdesign_mcp")
                    scheduler_cmd = [
                        sys.executable,
                        str(scheduler),
                        "run",
                        "--project", "rdesign_mcp",
                        "--profile", profile,
                        "--priority", priority,
                        "--device", str(gpu_device),
                    ]
                    if timeout_seconds:
                        scheduler_cmd.extend(["--timeout", str(timeout_seconds)])
                    cmd = scheduler_cmd + ["--"] + cmd

                # Run script
                log_file = job_dir / "job.log"
                with open(log_file, 'w') as log:
                    process = subprocess.Popen(
                        cmd,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        cwd=str(Path(script_path).parent.parent)
                    )
                    self._running_jobs[job_id] = process
                    process.wait()

                if job_id in self._cancelled_jobs:
                    metadata["status"] = JobStatus.CANCELLED.value
                    metadata["error"] = None
                elif process.returncode == 0:
                    metadata["status"] = JobStatus.COMPLETED.value
                else:
                    metadata["status"] = JobStatus.FAILED.value
                    metadata["error"] = f"Process exited with code {process.returncode}"

            except Exception as e:
                metadata["status"] = JobStatus.FAILED.value
                metadata["error"] = str(e)
                logger.error(f"Job {job_id} failed: {e}")

            finally:
                metadata["completed_at"] = datetime.now().isoformat()
                self._write_result_manifest(job_id, job_dir, output_path)
                self._save_metadata(job_id, metadata)
                self._running_jobs.pop(job_id, None)
                self._cancelled_jobs.discard(job_id)

        thread = threading.Thread(target=run_job, daemon=True)
        thread.start()

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a submitted job."""
        if not self.validate_job_id(job_id):
            return {"status": "error", "error": "Invalid job id"}
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        result = {
            "job_id": job_id,
            "job_name": metadata.get("job_name"),
            "status": metadata["status"],
            "submitted_at": metadata.get("submitted_at"),
            "started_at": metadata.get("started_at"),
            "completed_at": metadata.get("completed_at")
        }

        if metadata["status"] == JobStatus.FAILED.value:
            result["error"] = metadata.get("error")

        return result

    def get_job_result(self, job_id: str) -> Dict[str, Any]:
        """Get results of a completed job."""
        if not self.validate_job_id(job_id):
            return {"status": "error", "error": "Invalid job id"}
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        if metadata["status"] != JobStatus.COMPLETED.value:
            return {
                "status": "error",
                "error": f"Job not completed. Current status: {metadata['status']}"
            }

        # Load output
        job_dir = self._job_dir(job_id)
        manifest = job_dir / "result-manifest.json"
        candidates: list[Path] = []
        if manifest.is_file():
            try:
                files = json.loads(manifest.read_text()).get("files", [])
                candidates = [
                    Path(item) if Path(item).is_absolute() else job_dir / item
                    for item in files
                ]
            except (OSError, json.JSONDecodeError, AttributeError):
                return {"status": "error", "error": "Invalid result manifest"}
        if not candidates:
            candidates = [job_dir / "output.json"]
            if not candidates[0].is_file():
                candidates = sorted(job_dir.rglob("*.json"))
        for output_file in candidates:
            output_file = output_file.expanduser().resolve()
            trusted = Path(os.environ.get("RDESIGN_TRUSTED_ROOT", "/data1024")).resolve()
            try:
                output_file.relative_to(trusted)
            except ValueError:
                continue
            if output_file.is_file():
                try:
                    return {"status": "success", "result": json.loads(output_file.read_text())}
                except json.JSONDecodeError:
                    return {"status": "error", "error": "Invalid output file format"}
        return {"status": "error", "error": "Output file not found"}

    def get_job_log(self, job_id: str, tail: int = 50) -> Dict[str, Any]:
        """Get log output from a job."""
        if not self.validate_job_id(job_id):
            return {"status": "error", "error": "Invalid job id"}
        if tail < 0:
            return {"status": "error", "error": "tail must be non-negative"}
        job_dir = self._job_dir(job_id)
        log_file = job_dir / "job.log"

        if not log_file.exists():
            return {"status": "error", "error": f"Log not found for job {job_id}"}

        try:
            with open(log_file) as f:
                lines = f.readlines()

            return {
                "status": "success",
                "job_id": job_id,
                "log_lines": lines[-tail:] if tail else lines,
                "total_lines": len(lines)
            }
        except Exception as e:
            return {"status": "error", "error": f"Failed to read log: {e}"}

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a running job."""
        if not self.validate_job_id(job_id):
            return {"status": "error", "error": "Invalid job id"}
        if job_id in self._running_jobs:
            try:
                process = self._running_jobs[job_id]
                self._cancelled_jobs.add(job_id)
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                metadata = self._load_metadata(job_id)
                if metadata:
                    metadata["status"] = JobStatus.CANCELLED.value
                    metadata["completed_at"] = datetime.now().isoformat()
                    self._save_metadata(job_id, metadata)
                return {"status": "success", "message": f"Job {job_id} cancelled"}
            except Exception as e:
                return {"status": "error", "error": f"Failed to cancel job: {e}"}

        return {"status": "error", "error": f"Job {job_id} not running"}

    def list_jobs(self, status: Optional[str] = None) -> Dict[str, Any]:
        """List all jobs, optionally filtered by status."""
        try:
            jobs = []
            for job_dir in self.jobs_dir.iterdir():
                if job_dir.is_dir():
                    metadata = self._load_metadata(job_dir.name)
                    if metadata:
                        if status is None or metadata["status"] == status:
                            jobs.append({
                                "job_id": metadata["job_id"],
                                "job_name": metadata.get("job_name"),
                                "status": metadata["status"],
                                "submitted_at": metadata.get("submitted_at")
                            })

            return {"status": "success", "jobs": jobs, "total": len(jobs)}
        except Exception as e:
            return {"status": "error", "error": f"Failed to list jobs: {e}"}

    def _save_metadata(self, job_id: str, metadata: Dict):
        """Save job metadata to disk."""
        with self._metadata_lock:
            try:
                meta_file = self._job_dir(job_id) / "metadata.json"
                meta_file.parent.mkdir(parents=True, exist_ok=True)
                temporary = meta_file.with_suffix(".json.tmp")
                temporary.write_text(json.dumps(metadata, indent=2) + "\n")
                temporary.replace(meta_file)
            except Exception as e:
                logger.error(f"Failed to save metadata for job {job_id}: {e}")

    def _load_metadata(self, job_id: str) -> Optional[Dict]:
        """Load job metadata from disk."""
        with self._metadata_lock:
            try:
                meta_file = self._job_dir(job_id) / "metadata.json"
                if meta_file.exists():
                    return json.loads(meta_file.read_text())
            except Exception as e:
                logger.error(f"Failed to load metadata for job {job_id}: {e}")
        return None

    def _write_result_manifest(self, job_id: str, job_dir: Path, output_path: Path | None) -> None:
        files: list[str] = []
        if output_path is not None:
            if output_path.is_file():
                files.append(str(output_path))
            elif output_path.is_dir():
                files.extend(str(path) for path in sorted(output_path.rglob("*.json")))
        for path in sorted(job_dir.rglob("*.json")):
            if path.name in {"metadata.json", "result-manifest.json"}:
                continue
            files.append(str(path))
        files = list(dict.fromkeys(files))
        (job_dir / "result-manifest.json").write_text(
            json.dumps({"files": files}, indent=2) + "\n"
        )

# Global job manager instance
job_manager = JobManager()
