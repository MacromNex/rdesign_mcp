# Step 6: MCP Tools Documentation

## Server Information
- **Server Name**: RDesign
- **Version**: 1.0.0
- **Created Date**: 2024-12-25
- **Server Path**: `src/server.py`
- **Language**: Python 3.10+
- **Framework**: FastMCP

## Overview

The RDesign MCP Server provides both synchronous and asynchronous APIs for RNA sequence design and analysis. It wraps three core scripts from Step 5 into MCP tools with comprehensive job management for long-running tasks.

## Job Management Tools

All async operations use a centralized job management system for tracking long-running tasks.

| Tool | Description | Returns |
|------|-------------|---------|
| `get_job_status` | Check job progress and status | Job metadata with timestamps |
| `get_job_result` | Get completed job results | Job output data or error |
| `get_job_log` | View job execution logs | Log lines with timestamps |
| `cancel_job` | Cancel running job | Success/error message |
| `list_jobs` | List all jobs with optional filtering | Array of job summaries |

### Job Management Workflow

```
1. Submit job → Returns job_id
2. Monitor: get_job_status(job_id) → Check progress
3. Get logs: get_job_log(job_id) → View execution details
4. Get result: get_job_result(job_id) → Retrieve output when completed
```

## Sync Tools (Fast Operations < 10 min)

These tools return results immediately for quick operations.

| Tool | Description | Source Script | Est. Runtime | Input |
|------|-------------|---------------|--------------|-------|
| `predict_rna_sequence_with_ss` | Generate RNA sequences with secondary structure constraints | `rna_sequence_design.py` | ~30 sec - 2 min | PDB + SS files |
| `predict_rna_sequence_no_ss` | Generate RNA sequences from structure only | `rna_sequence_design.py` | ~30 sec - 2 min | PDB file |
| `analyze_rna_dataset` | Analyze RNA datasets with statistics | `rna_data_loading.py` | ~5 sec | Dataset directory |
| `evaluate_rna_model` | Comprehensive model evaluation | `rna_model_evaluation.py` | ~2 min | Test data + model |

### Tool Details

#### predict_rna_sequence_with_ss
- **Description**: Design RNA sequences that fold into specified tertiary structures with secondary structure constraints
- **Source Script**: `scripts/rna_sequence_design.py`
- **Estimated Runtime**: ~30 seconds to 2 minutes

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| pdb_file | str | Yes | - | Path to PDB file with 3D RNA structure |
| ss_file | str | Yes | - | Path to .npy file with secondary structure contact map |
| output_file | str | No | None | Optional path to save results as FASTA |
| device | int | No | -1 | Device for computation (-1 for CPU, 0+ for GPU) |
| temperature | float | No | 1.0 | Sampling temperature for sequence generation |

**Example:**
```
Use predict_rna_sequence_with_ss with pdb_file "data/structure.pdb" and ss_file "data/structure.npy"
```

#### predict_rna_sequence_no_ss
- **Description**: Generate RNA sequences from 3D structure without secondary structure constraints
- **Source Script**: `scripts/rna_sequence_design.py`
- **Estimated Runtime**: ~30 seconds to 2 minutes

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| pdb_file | str | Yes | - | Path to PDB file with 3D RNA structure |
| output_file | str | No | None | Optional path to save results as FASTA |
| device | int | No | -1 | Device for computation (-1 for CPU, 0+ for GPU) |
| temperature | float | No | 1.0 | Sampling temperature for sequence generation |

**Example:**
```
Use predict_rna_sequence_no_ss with pdb_file "examples/data/sample.pdb"
```

#### analyze_rna_dataset
- **Description**: Load and analyze RNA structure datasets with comprehensive statistics
- **Source Script**: `scripts/rna_data_loading.py`
- **Estimated Runtime**: ~5 seconds

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| data_root | str | Yes | - | Path to RNA dataset directory (e.g., data/RNAsolo/) |
| output_dir | str | No | None | Optional directory to save analysis results |
| max_samples | int | No | None | Limit number of samples for quick analysis |

**Example:**
```
Use analyze_rna_dataset with data_root "data/RNAsolo/"
```

#### evaluate_rna_model
- **Description**: Comprehensive evaluation of RDesign models with detailed metrics
- **Source Script**: `scripts/rna_model_evaluation.py`
- **Estimated Runtime**: ~2 minutes

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| data_root | str | Yes | - | Path to test dataset directory |
| checkpoint_path | str | Yes | - | Path to trained model checkpoint (.pth) |
| output_dir | str | No | None | Optional directory to save evaluation results |
| device | str | No | "auto" | Computing device ("auto", "cuda", "cpu") |

**Example:**
```
Use evaluate_rna_model with data_root "data/RNAsolo/" and checkpoint_path "repo/RDesign/checkpoints/checkpoint.pth"
```

---

## Submit Tools (Long Operations > 10 min)

These tools return a job_id for tracking long-running or batch operations.

| Tool | Description | Source Script | Est. Runtime | Batch Support |
|------|-------------|---------------|--------------|---------------|
| `submit_rna_sequence_prediction_with_ss` | Background RNA prediction with SS | `rna_sequence_design.py` | Variable | ✅ Yes |
| `submit_rna_sequence_prediction_no_ss` | Background RNA prediction | `rna_sequence_design.py` | Variable | ✅ Yes |
| `submit_rna_batch_evaluation` | Batch evaluation of multiple structures | `rna_model_evaluation.py` | >10 min | ✅ Yes |
| `submit_batch_rna_prediction` | Batch prediction for multiple structures | `rna_sequence_design.py` | Variable | ✅ Yes |

### Tool Details

#### submit_rna_sequence_prediction_with_ss
- **Description**: Submit RNA sequence generation with secondary structure for background processing
- **Source Script**: `scripts/rna_sequence_design.py`
- **Estimated Runtime**: Variable (depends on structure complexity)
- **Supports Batch**: ✅ Yes

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| pdb_file | str | Yes | - | Path to PDB file with 3D RNA structure |
| ss_file | str | Yes | - | Path to .npy file with secondary structure |
| output_dir | str | No | None | Directory to save outputs |
| device | int | No | -1 | Device for computation (-1 for CPU, 0+ for GPU) |
| temperature | float | No | 1.0 | Sampling temperature |
| job_name | str | No | auto | Custom job name for tracking |

**Example:**
```
Submit RNA prediction with SS for "data/complex_structure.pdb" and "data/complex_structure.npy"
```

#### submit_batch_rna_prediction
- **Description**: Submit batch RNA sequence prediction for multiple structures
- **Source Script**: `scripts/rna_sequence_design.py`
- **Estimated Runtime**: Variable (depends on number of structures)
- **Supports Batch**: ✅ Yes

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_files | List[str] | Yes | - | List of PDB file paths to process |
| prediction_type | str | No | "with_ss" | Type of prediction ("with_ss" or "no_ss") |
| ss_files | List[str] | No | None | List of SS files (required if prediction_type="with_ss") |
| output_dir | str | No | None | Directory to save all outputs |
| device | int | No | -1 | Device for computation |
| temperature | float | No | 1.0 | Sampling temperature for all predictions |
| job_name | str | No | auto | Custom job name |

**Example:**
```
Submit batch RNA prediction with input_files ["struct1.pdb", "struct2.pdb"] and prediction_type "no_ss"
```

---

## Utility Tools

Additional tools for validation and information.

| Tool | Description | Returns |
|------|-------------|---------|
| `validate_rna_structure` | Validate PDB file format | Validation status and file info |
| `get_example_data` | Get available example datasets | List of example files and directories |
| `get_available_configs` | Get configuration file information | Available config files with descriptions |

### Tool Details

#### validate_rna_structure
**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| pdb_file | str | Yes | Path to PDB file to validate |

**Example:**
```
Use validate_rna_structure with pdb_file "data/sample.pdb"
```

#### get_example_data
**Parameters:** None

**Example:**
```
Use get_example_data to see available test files
```

#### get_available_configs
**Parameters:** None

**Example:**
```
Use get_available_configs to see available configuration options
```

---

## Workflow Examples

### Quick Analysis (Sync)
```
1. Validate input: validate_rna_structure with pdb_file "data/sample.pdb"
2. Analyze dataset: analyze_rna_dataset with data_root "data/RNAsolo/"
3. Quick prediction: predict_rna_sequence_no_ss with pdb_file "data/sample.pdb"
→ All return results immediately
```

### Long-Running Task (Async)
```
1. Submit: submit_rna_sequence_prediction_with_ss with pdb_file "data/complex.pdb" and ss_file "data/complex.npy"
   → Returns: {"job_id": "abc12345", "status": "submitted"}

2. Monitor: get_job_status with job_id "abc12345"
   → Returns: {"status": "running", "started_at": "2024-12-25T10:30:00"}

3. Check logs: get_job_log with job_id "abc12345"
   → Returns: {"log_lines": ["Processing structure...", "Generating sequences..."], "total_lines": 25}

4. Get result: get_job_result with job_id "abc12345"
   → Returns: {"status": "success", "result": {"sequences": [...], "recovery_rate": 0.85}}
```

### Batch Processing
```
1. Submit batch: submit_batch_rna_prediction with input_files ["file1.pdb", "file2.pdb", "file3.pdb"] and prediction_type "no_ss"
   → Returns: {"job_id": "batch789", "status": "submitted"}

2. Monitor progress: get_job_status with job_id "batch789"
   → Returns: {"status": "running", "progress": "Processing 2/3 structures"}

3. Get all results: get_job_result with job_id "batch789"
   → Returns: {"status": "success", "result": {"batch_results": [...], "summary": {...}}}
```

## Configuration Options

The server supports multiple configuration files in the `configs/` directory:

| Config File | Description | Use Case |
|-------------|-------------|----------|
| `default.json` | Balanced default settings | General use |
| `production.json` | High-quality, comprehensive analysis | Production workflows |
| `fast_eval.json` | Quick testing settings | Development/CI |
| `cpu_only.json` | CPU-only environments | No CUDA available |

### Configuration Structure
```json
{
  "model": {
    "hidden": 128,
    "k_neighbors": 30,
    "vocab_size": 4
  },
  "processing": {
    "seed": 111,
    "batch_size": 1,
    "device": "auto"
  },
  "rna": {
    "alphabet": "AUCG",
    "required_atoms": ["P", "C1'", "N1", "N9"]
  }
}
```

## Error Handling

All tools return structured error responses:

```json
{
  "status": "error",
  "error": "Detailed error message",
  "error_type": "FileNotFoundError|ValueError|RuntimeError"
}
```

Common error scenarios:
- **File not found**: Invalid input paths
- **Invalid format**: Malformed PDB or configuration files
- **Device unavailable**: CUDA requested but not available
- **Job not found**: Invalid job_id provided
- **Job not completed**: Attempting to get results from running job

## Performance Considerations

### Memory Usage
- **Low**: Dataset analysis (~1GB RAM)
- **Medium**: Single sequence prediction (~2GB RAM)
- **High**: Batch evaluation (~2.5GB RAM)

### Runtime Optimization
1. **GPU Acceleration**: Use device=0 for 5-10x speedup
2. **Batch Processing**: Use batch tools for multiple structures
3. **Fast Configs**: Use `fast_eval.json` for development
4. **Job Management**: Use async tools for long-running tasks

## Dependencies

### Required
```
fastmcp>=2.14.0
loguru>=0.7.0
torch>=1.11.0
numpy>=1.20.0
scikit-learn>=1.0.0
```

### Optional (for full functionality)
```
torch-geometric>=2.0.0
rdkit-pypi
seaborn
matplotlib
```

## Installation & Usage

### Installation
```bash
# Use mamba (preferred) or conda
mamba activate ./env
pip install fastmcp loguru
```

### Development Mode
```bash
fastmcp dev src/server.py
```

### Production Use with Claude Desktop
```json
{
  "mcpServers": {
    "RDesign": {
      "command": "mamba",
      "args": ["run", "-p", "./env", "python", "src/server.py"]
    }
  }
}
```

### CLI Installation
```bash
fastmcp install claude-code src/server.py
```

## Success Criteria

- [x] MCP server created at `src/server.py`
- [x] Job manager implemented for async operations
- [x] Sync tools created for fast operations (<10 min)
- [x] Submit tools created for long-running operations (>10 min)
- [x] Batch processing support for applicable tools
- [x] Job management tools working (status, result, log, cancel, list)
- [x] All tools have clear descriptions for LLM use
- [x] Error handling returns structured responses
- [x] Server starts without errors
- [x] Comprehensive documentation provided

## Testing

### Basic Functionality Test
```bash
python test_server.py
```

### Manual Testing
```python
# Test job manager
from src.jobs.manager import job_manager
result = job_manager.list_jobs()
print(result)

# Test validation
from pathlib import Path
print(Path('./examples/data').exists())
print(Path('./configs').exists())
```

---

**Last Updated**: December 25, 2024
**Version**: 1.0.0
**Status**: Production Ready ✅