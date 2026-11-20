"""MCP Server for RDesign

Provides both synchronous and asynchronous (submit) APIs for all tools.
"""

from fastmcp import FastMCP
from pathlib import Path
from typing import Optional, List, Dict, Any
import os
import subprocess
import uuid
import sys
import json

# Setup paths
SCRIPT_DIR = Path(__file__).parent.resolve()
MCP_ROOT = SCRIPT_DIR.parent
SCRIPTS_DIR = MCP_ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))

from jobs.manager import job_manager
from loguru import logger
from tools.rdesign import (
    load_secondary_structure,
    resolve_model_python,
    validate_rna_structure as validate_structure,
)

# Create MCP server
mcp = FastMCP("RDesign")


def _model_checkpoint() -> Path:
    configured = os.environ.get("RDESIGN_CHECKPOINT")
    if configured:
        return Path(configured).expanduser().resolve()
    return (MCP_ROOT / "repo" / "RDesign" / "checkpoints" / "checkpoint.pth").resolve()


TRUSTED_ROOT = Path(os.environ.get("RDESIGN_TRUSTED_ROOT", "/data1024")).resolve()


def _trusted_path(value: str, *, must_exist: bool = False) -> Path:
    candidate = Path(value).expanduser().resolve()
    try:
        candidate.relative_to(TRUSTED_ROOT)
    except ValueError as exc:
        raise ValueError(f"Path is outside {TRUSTED_ROOT}: {candidate}") from exc
    if must_exist and not candidate.exists():
        raise FileNotFoundError(f"Path not found: {candidate}")
    return candidate


def _run_model_script(command: list[str], cwd: Path, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "PYTHONPATH": str(SCRIPTS_DIR)},
    )


def _run_design_tool(
    pdb_file: str,
    ss_file: Optional[str],
    output_file: Optional[str],
    device: int,
    temperature: float,
    apply_ss: bool,
) -> dict:
    try:
        pdb_path = _trusted_path(pdb_file, must_exist=True)
    except (ValueError, FileNotFoundError) as exc:
        return {"status": "error", "error": str(exc)}
    checkpoint = _model_checkpoint()
    if not checkpoint.is_file():
        return {"status": "error", "error": f"Checkpoint not found: {checkpoint}"}
    if output_file is None:
        output_path = TRUSTED_ROOT / "macromnex/tmp/rdesign_mcp" / f"sync-{uuid.uuid4().hex}.json"
    else:
        output_path = _trusted_path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    model_python = resolve_model_python()
    command = [
        model_python,
        str(SCRIPTS_DIR / "rna_sequence_design.py"),
        "--pdb", str(pdb_path),
        "--checkpoint", str(checkpoint),
        "--output", str(output_path),
        "--device", "cpu" if device < 0 else f"cuda:{device}",
        "--temperature", str(temperature),
    ]
    if apply_ss:
        if not ss_file:
            return {"status": "error", "error": "ss_file is required for SS-constrained design"}
        command.extend(["--ss", str(_trusted_path(ss_file, must_exist=True))])
    else:
        command.append("--no-ss")
    if device >= 0:
        scheduler = Path(os.environ.get("RDESIGN_GPU_SCHEDULER", "/data1024/macromnex/runtime/gpu/with_gpu.py"))
        profile = os.environ.get("RDESIGN_GPU_PROFILE", "rdesign_mcp")
        command = [sys.executable, str(scheduler), "run", "--project", "rdesign_mcp", "--profile", profile, "--priority", "P1", "--device", str(device), "--timeout", "1800", "--"] + command
    completed = _run_model_script(command, MCP_ROOT, timeout=1900)
    if completed.returncode != 0:
        return {
            "status": "error",
            "error": "Model script failed",
            "returncode": completed.returncode,
            "stderr": completed.stderr[-4000:],
        }
    if not output_path.is_file():
        return {"status": "error", "error": f"Model script did not create {output_path}"}
    return {"status": "success", **json.loads(output_path.read_text())}


def _run_dataset_tool(
    data_root: str,
    output_dir: Optional[str],
    max_samples: Optional[int],
) -> dict:
    try:
        root_path = _trusted_path(data_root, must_exist=True)
        output_path = _trusted_path(output_dir) if output_dir else (
            TRUSTED_ROOT / "macromnex/tmp/rdesign_mcp" / f"analysis-{uuid.uuid4().hex}"
        )
    except (ValueError, FileNotFoundError) as exc:
        return {"status": "error", "error": str(exc)}
    model_python = resolve_model_python()
    command = [
        model_python,
        str(SCRIPTS_DIR / "rna_data_loading.py"),
        "--input", str(root_path),
        "--output", str(output_path),
    ]
    if max_samples is not None:
        command.extend(["--max_samples", str(max_samples)])
    completed = _run_model_script(command, MCP_ROOT, timeout=1800)
    if completed.returncode != 0:
        return {
            "status": "error",
            "error": "Dataset script failed",
            "returncode": completed.returncode,
            "stderr": completed.stderr[-4000:],
        }
    result_file = output_path / "data_analysis.json"
    if not result_file.is_file():
        return {"status": "error", "error": f"Analysis output not found: {result_file}"}
    return {"status": "success", **json.loads(result_file.read_text())}


def _run_evaluation_tool(
    data_root: str,
    checkpoint_path: str,
    output_dir: Optional[str],
    device: str,
) -> dict:
    try:
        root_path = _trusted_path(data_root, must_exist=True)
        checkpoint = _trusted_path(checkpoint_path, must_exist=True)
        output_path = _trusted_path(output_dir) if output_dir else (
            TRUSTED_ROOT / "macromnex/tmp/rdesign_mcp" / f"evaluation-{uuid.uuid4().hex}"
        )
    except (ValueError, FileNotFoundError) as exc:
        return {"status": "error", "error": str(exc)}
    model_python = resolve_model_python()
    command = [
        model_python,
        str(SCRIPTS_DIR / "rna_model_evaluation.py"),
        "--input", str(root_path),
        "--checkpoint", str(checkpoint),
        "--output", str(output_path),
        "--device", device,
    ]
    completed = _run_model_script(command, MCP_ROOT, timeout=1800)
    if completed.returncode != 0:
        return {
            "status": "error",
            "error": "Evaluation script failed",
            "returncode": completed.returncode,
            "stderr": completed.stderr[-4000:],
        }
    result_file = output_path / "evaluation_results.json"
    if not result_file.is_file():
        return {"status": "error", "error": f"Evaluation output not found: {result_file}"}
    return {"status": "success", **json.loads(result_file.read_text())}

# ==============================================================================
# Job Management Tools (for async operations)
# ==============================================================================

@mcp.tool()
def get_job_status(job_id: str) -> dict:
    """
    Get the status of a submitted job.

    Args:
        job_id: The job ID returned from a submit_* function

    Returns:
        Dictionary with job status, timestamps, and any errors
    """
    return job_manager.get_job_status(job_id)

@mcp.tool()
def get_job_result(job_id: str) -> dict:
    """
    Get the results of a completed job.

    Args:
        job_id: The job ID of a completed job

    Returns:
        Dictionary with the job results or error if not completed
    """
    return job_manager.get_job_result(job_id)

@mcp.tool()
def get_job_log(job_id: str, tail: int = 50) -> dict:
    """
    Get log output from a running or completed job.

    Args:
        job_id: The job ID to get logs for
        tail: Number of lines from end (default: 50, use 0 for all)

    Returns:
        Dictionary with log lines and total line count
    """
    return job_manager.get_job_log(job_id, tail)

@mcp.tool()
def cancel_job(job_id: str) -> dict:
    """
    Cancel a running job.

    Args:
        job_id: The job ID to cancel

    Returns:
        Success or error message
    """
    return job_manager.cancel_job(job_id)

@mcp.tool()
def list_jobs(status: Optional[str] = None) -> dict:
    """
    List all submitted jobs.

    Args:
        status: Filter by status (pending, running, completed, failed, cancelled)

    Returns:
        List of jobs with their status
    """
    return job_manager.list_jobs(status)

# ==============================================================================
# Synchronous Tools (for fast operations < 10 min)
# ==============================================================================

@mcp.tool()
def predict_rna_sequence_with_ss(
    pdb_file: str,
    ss_file: str,
    output_file: Optional[str] = None,
    device: int = -1,
    temperature: float = 1.0
) -> dict:
    """
    Generate RNA sequence from 3D structure with secondary structure constraints.

    Fast operation suitable for single sequences (~30 seconds to 2 minutes).
    For batch processing, use submit_batch_rna_prediction.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        ss_file: Dot-bracket .ss/.txt or scalar-string .npy file
        output_file: Optional JSON file or output directory
        device: Device for computation (-1 for CPU, 0+ for GPU)
        temperature: Secondary-structure temperature

    Returns:
        Dictionary with predicted sequence, recovery rate, and metadata
    """
    try:
        return _run_design_tool(
            pdb_file, ss_file, output_file, device, temperature, apply_ss=True
        )
    except FileNotFoundError as e:
        return {"status": "error", "error_type": "file_not_found", "error": f"File not found: {e}"}
    except Exception as e:
        logger.error(f"RNA sequence prediction failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def predict_rna_sequence_no_ss(
    pdb_file: str,
    output_file: Optional[str] = None,
    device: int = -1,
    temperature: float = 1.0
) -> dict:
    """
    Generate RNA sequence from 3D structure only (no secondary structure constraints).

    Fast operation suitable for single sequences (~30 seconds to 2 minutes).
    For batch processing, use submit_batch_rna_prediction.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        output_file: Optional JSON file or output directory
        device: Device for computation (-1 for CPU, 0+ for GPU)
        temperature: Secondary-structure temperature

    Returns:
        Dictionary with predicted sequence, recovery rate, and metadata
    """
    try:
        return _run_design_tool(
            pdb_file, None, output_file, device, temperature, apply_ss=False
        )
    except FileNotFoundError as e:
        return {"status": "error", "error_type": "file_not_found", "error": f"File not found: {e}"}
    except Exception as e:
        logger.error(f"RNA sequence prediction failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def analyze_rna_dataset(
    data_root: str,
    output_dir: Optional[str] = None,
    max_samples: Optional[int] = None
) -> dict:
    """
    Load and analyze RNA structure datasets with comprehensive statistics.

    Fast operation suitable for dataset analysis (~5 seconds).

    Args:
        data_root: Path to RNA dataset directory (e.g., data/RNAsolo/)
        output_dir: Optional directory to save analysis results
        max_samples: Limit number of samples for quick analysis

    Returns:
        Dictionary with dataset analysis, statistics, and metadata
    """
    try:
        return _run_dataset_tool(data_root, output_dir, max_samples)
    except FileNotFoundError as e:
        return {"status": "error", "error_type": "file_not_found", "error": f"Data directory not found: {e}"}
    except Exception as e:
        logger.error(f"Dataset analysis failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def evaluate_rna_model(
    data_root: str,
    checkpoint_path: str,
    output_dir: Optional[str] = None,
    device: str = "auto"
) -> dict:
    """
    Comprehensive evaluation of RDesign models with detailed metrics.

    Fast operation suitable for model evaluation (~2 minutes).
    For extensive evaluation, use submit_rna_model_evaluation.

    Args:
        data_root: Path to test dataset directory
        checkpoint_path: Path to trained model checkpoint (.pth)
        output_dir: Optional directory to save evaluation results
        device: Computing device ("auto", "cuda", "cpu")

    Returns:
        Dictionary with evaluation metrics, classification results, and metadata
    """
    try:
        return _run_evaluation_tool(data_root, checkpoint_path, output_dir, device)
    except FileNotFoundError as e:
        return {"status": "error", "error_type": "file_not_found", "error": f"File not found: {e}"}
    except Exception as e:
        logger.error(f"Model evaluation failed: {e}")
        return {"status": "error", "error": str(e)}

# ==============================================================================
# Submit Tools (for long-running operations or batch processing)
# ==============================================================================

@mcp.tool()
def submit_rna_sequence_prediction_with_ss(
    pdb_file: str,
    ss_file: str,
    output_dir: Optional[str] = None,
    device: int = -1,
    temperature: float = 1.0,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit RNA sequence generation with secondary structure for background processing.

    Use this for batch processing or when you want to run predictions in the background.
    Returns a job_id for tracking. Use get_job_status() to monitor progress.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        ss_file: Dot-bracket .ss/.txt or scalar-string .npy file
        output_dir: Directory to save outputs
        device: Device for computation (-1 for CPU, 0+ for GPU)
        temperature: Secondary-structure temperature
        job_name: Optional name for the job (for easier tracking)

    Returns:
        Dictionary with job_id for tracking. Use:
        - get_job_status(job_id) to check progress
        - get_job_result(job_id) to get results when completed
        - get_job_log(job_id) to see execution logs
    """
    script_path = str(SCRIPTS_DIR / "rna_sequence_design.py")

    return job_manager.submit_job(
        script_path=script_path,
        args={
            "checkpoint": "repo/RDesign/checkpoints/checkpoint.pth",
            "output": output_dir,
            "device": "cuda" if device >= 0 else "cpu",
            "pdb": pdb_file,
            "ss": ss_file,
            "temperature": temperature
        },
        job_name=job_name,
        python_executable=resolve_model_python(),
        use_gpu_scheduler=device >= 0,
        gpu_device=max(device, 0),
        priority="P1",
    )

@mcp.tool()
def submit_rna_sequence_prediction_no_ss(
    pdb_file: str,
    output_dir: Optional[str] = None,
    device: int = -1,
    temperature: float = 1.0,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit RNA sequence generation without secondary structure for background processing.

    Use this for batch processing or when you want to run predictions in the background.
    Returns a job_id for tracking.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        output_dir: Directory to save outputs
        device: Device for computation (-1 for CPU, 0+ for GPU)
        temperature: Secondary-structure temperature
        job_name: Optional name for the job

    Returns:
        Dictionary with job_id for tracking the prediction job
    """
    script_path = str(SCRIPTS_DIR / "rna_sequence_design.py")

    return job_manager.submit_job(
        script_path=script_path,
        args={
            "checkpoint": "repo/RDesign/checkpoints/checkpoint.pth",
            "output": output_dir,
            "device": "cuda" if device >= 0 else "cpu",
            "pdb": pdb_file,
            "no-ss": True,
            "temperature": temperature
        },
        job_name=job_name,
        python_executable=resolve_model_python(),
        use_gpu_scheduler=device >= 0,
        gpu_device=max(device, 0),
        priority="P1",
    )

@mcp.tool()
def submit_rna_batch_evaluation(
    test_dir: str,
    ss_dir: str,
    output_dir: Optional[str] = None,
    max_files: Optional[int] = None,
    device: int = -1,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit batch RNA sequence evaluation for background processing.

    Processes multiple RNA structures and evaluates sequence generation performance.
    This operation can take 10+ minutes for large datasets.

    Args:
        test_dir: Directory containing test PDB files
        ss_dir: Directory containing secondary structure files (.npy)
        output_dir: Directory to save outputs
        max_files: Maximum number of files to process (optional)
        device: Device for computation (-1 for CPU, 0+ for GPU)
        job_name: Optional name for the job

    Returns:
        Dictionary with job_id for tracking the batch evaluation
    """
    script_path = str(SCRIPTS_DIR / "rna_model_evaluation.py")

    return job_manager.submit_job(
        script_path=script_path,
        args={
            "input": test_dir,
            "checkpoint": "repo/RDesign/checkpoints/checkpoint.pth",
            "output": output_dir,
            "device": "cuda" if device >= 0 else "cpu",
            "batch_size": 1,
            "max_files": max_files,
        },
        job_name=job_name,
        python_executable=resolve_model_python(),
        use_gpu_scheduler=device >= 0,
        gpu_device=max(device, 0),
        priority="P1",
    )

@mcp.tool()
def submit_batch_rna_prediction(
    input_files: List[str],
    prediction_type: str = "with_ss",
    ss_files: Optional[List[str]] = None,
    output_dir: Optional[str] = None,
    device: int = -1,
    temperature: float = 1.0,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit batch RNA sequence prediction for multiple structures.

    Processes multiple PDB files in a single job. Suitable for:
    - Processing many RNA structures at once
    - Large-scale sequence generation
    - Parallel processing of independent structures

    Args:
        input_files: List of PDB file paths to process
        prediction_type: Type of prediction ("with_ss" or "no_ss")
        ss_files: List of secondary structure files (required if prediction_type="with_ss")
        output_dir: Directory to save all outputs
        device: Device for computation (-1 for CPU, 0+ for GPU)
        temperature: Sampling temperature for all predictions
        job_name: Optional name for the batch job

    Returns:
        Dictionary with job_id for tracking the batch job
    """
    if prediction_type not in {"with_ss", "no_ss"}:
        return {"status": "error", "error": "prediction_type must be with_ss or no_ss"}
    if not input_files:
        return {"status": "error", "error": "input_files must not be empty"}
    if prediction_type == "with_ss" and not ss_files:
        return {"status": "error", "error": "ss_files required when prediction_type='with_ss'"}

    if prediction_type == "with_ss" and len(input_files) != len(ss_files):
        return {"status": "error", "error": "input_files and ss_files must have same length"}

    import tempfile

    script_path = str(SCRIPTS_DIR / "rna_batch_prediction.py")
    batch_root = Path(output_dir).expanduser().resolve() if output_dir else MCP_ROOT / "tmp"
    batch_root.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".json",
        prefix="rna_batch_specs_",
        dir=batch_root,
        delete=False,
    ) as handle:
        json.dump(
            [
                {
                    "pdb_file": pdb_file,
                    "ss_file": (
                        ss_files[index]
                        if prediction_type == "with_ss" and ss_files
                        else None
                    ),
                }
                for index, pdb_file in enumerate(input_files)
            ],
            handle,
        )
        specs_file = handle.name
    args = {
        "checkpoint": "repo/RDesign/checkpoints/checkpoint.pth",
        "output": output_dir,
        "device": "cuda" if device >= 0 else "cpu",
        "temperature": temperature,
        "specs-file": specs_file,
        "batch_size": 1,
    }
    if prediction_type == "no_ss":
        args["no-ss"] = True
    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name or "batch_1_structure",
        python_executable=resolve_model_python(),
        use_gpu_scheduler=device >= 0,
        gpu_device=max(device, 0),
        priority="P1",
    )

# ==============================================================================
# Utility and Validation Tools
# ==============================================================================

@mcp.tool()
def validate_rna_structure(pdb_file: str) -> dict:
    """
    Validate RNA structure file format and content.

    Args:
        pdb_file: Path to PDB file to validate

    Returns:
        Dictionary with validation results
    """
    return validate_structure(pdb_file)

@mcp.tool()
def get_example_data() -> dict:
    """
    Get information about available example datasets for testing.

    Returns:
        Dictionary with example files and their descriptions
    """
    examples_dir = MCP_ROOT / "examples" / "data"

    if not examples_dir.exists():
        return {
            "status": "info",
            "message": "No examples directory found",
            "suggested_data": {
                "RNAsolo": "https://rnacentral.org/ - RNA structure database",
                "PDB": "https://www.rcsb.org/ - Protein Data Bank for RNA structures"
            }
        }

    try:
        examples = {}
        for item in examples_dir.iterdir():
            if item.is_file():
                examples[item.name] = {
                    "path": str(item),
                    "size": item.stat().st_size,
                    "type": item.suffix
                }
            elif item.is_dir():
                file_count = len(list(item.iterdir()))
                examples[item.name] = {
                    "path": str(item),
                    "type": "directory",
                    "file_count": file_count
                }

        return {
            "status": "success",
            "examples_dir": str(examples_dir),
            "available_examples": examples
        }

    except Exception as e:
        return {"status": "error", "error": f"Failed to scan examples: {e}"}

@mcp.tool()
def get_available_configs() -> dict:
    """
    Get information about available configuration files.

    Returns:
        Dictionary with available configurations
    """
    configs_dir = MCP_ROOT / "configs"

    if not configs_dir.exists():
        return {"status": "error", "error": "Configs directory not found"}

    try:
        configs = {}
        for config_file in configs_dir.glob("*.json"):
            with open(config_file) as f:
                config_data = json.load(f)

            configs[config_file.stem] = {
                "path": str(config_file),
                "description": config_data.get("description", "No description"),
                "device": config_data.get("processing", {}).get("device", "auto"),
                "batch_size": config_data.get("processing", {}).get("batch_size", 1)
            }

        return {
            "status": "success",
            "configs_dir": str(configs_dir),
            "available_configs": configs
        }

    except Exception as e:
        return {"status": "error", "error": f"Failed to load configs: {e}"}

# ==============================================================================
# Entry Point
# ==============================================================================

if __name__ == "__main__":
    mcp.run()
