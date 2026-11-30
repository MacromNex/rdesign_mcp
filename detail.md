# RDesign MCP

> RNA sequence design and analysis tools for tertiary-structure-guided RNA generation

## Table of Contents
- [Overview](#overview)
- [Installation](#installation)
- [Local Usage (Scripts)](#local-usage-scripts)
- [MCP Server Installation](#mcp-server-installation)
- [Using with Claude Code](#using-with-claude-code)
- [Using with Gemini CLI](#using-with-gemini-cli)
- [Available Tools](#available-tools)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)

## Overview

RDesign MCP provides comprehensive RNA sequence design and analysis capabilities using deep learning models. It enables users to generate RNA sequences that fold into specified 3D structures, analyze RNA datasets, and evaluate model performance through both direct script usage and Model Context Protocol (MCP) integration.

### Features
- **RNA Sequence Design**: Generate sequences that fold into target 3D structures with/without secondary structure constraints
- **Dataset Analysis**: Comprehensive analysis of RNA structure datasets with statistics and visualization
- **Model Evaluation**: Detailed evaluation of RDesign models with accuracy metrics and performance analysis
- **Batch Processing**: Handle multiple structures and datasets efficiently through job management
- **MCP Integration**: Seamless integration with Claude Code and other MCP-compatible clients

### Directory Structure
```
./
├── README.md               # This file
├── env/                    # Conda environment
├── src/
│   ├── server.py           # MCP server (16 tools)
│   └── jobs/               # Job management system
├── scripts/
│   ├── rna_sequence_design.py      # RNA sequence generation
│   ├── rna_data_loading.py         # Dataset analysis
│   ├── rna_model_evaluation.py     # Model evaluation
│   └── lib/                        # Shared utilities
├── examples/
│   ├── data/                       # Demo data (sample.pdb)
│   └── notebooks/                  # Jupyter examples
├── configs/                        # Configuration files
│   ├── default.json               # Balanced settings
│   ├── production.json            # High-quality analysis
│   ├── fast_eval.json             # Quick testing
│   └── cpu_only.json              # CPU-only environments
└── repo/                          # Original RDesign repository
```

---

## Installation

### Prerequisites
- Conda or Mamba (mamba recommended for faster installation)
- Python 3.10+
- CUDA-compatible GPU (optional, for acceleration)

### Quick Setup

The setup script creates two isolated environments under `/data1024`; it does not write `env/` into the repository:

```bash
cd rdesign_mcp
export RDESIGN_RUNTIME_ROOT=/data1024/macromnex/runtime/rdesign_mcp
bash quick_setup.sh
```

It installs the Python 3.9 model stack and the Python 3.10 MCP stack. Set `RDESIGN_MODEL_PYTHON` before starting the server; model tools execute through that absolute interpreter.

### Manual Installation (Alternative)

If you prefer manual installation:

```bash
# Create conda environment
mamba create -p ./env python=3.10 -y
mamba activate ./env

# Install the pinned model and MCP environments under /data1024
export RDESIGN_RUNTIME_ROOT=/data1024/macromnex/runtime/rdesign_mcp
bash quick_setup.sh
```

---

## Local Usage (Scripts)

You can use the scripts directly without MCP for local processing.

### Available Scripts

| Script | Description | Example |
|--------|-------------|---------|
| `scripts/rna_sequence_design.py` | Generate RNA sequences from 3D structures | See below |
| `scripts/rna_data_loading.py` | Analyze RNA structure datasets | See below |
| `scripts/rna_model_evaluation.py` | Evaluate RDesign model performance | See below |

### Script Examples

#### RNA Sequence Design

```bash
# Activate environment
mamba activate ./env

# Generate RNA sequence from structure
python scripts/rna_sequence_design.py \
  --pdb examples/data/sample.pdb \
  --no-ss \
  --checkpoint "$RDESIGN_CHECKPOINT" \
  --output "$RDESIGN_TRUSTED_ROOT/macromnex/tmp/rdesign_mcp/sequence_design/" \
  --config configs/default.json
```

**Parameters:**
- `--pdb`: Single RNA PDB file; alternatively `--input` selects a dataset root
- `--ss`: Dot-bracket `.ss`/`.txt` file or scalar-string `.npy`; use `--no-ss` to disable constraints
- `--checkpoint, -c`: Official checkpoint (required; SHA-256 allowlisted)
- `--output, -o`: JSON file path or output directory
- `--device`: `auto`, `cpu`, `cuda`, or a CUDA index
- `--temperature`: Secondary-structure temperature (default: 0.5)

#### Dataset Analysis

```bash
python scripts/rna_data_loading.py \
  --input data/RNAsolo/ \
  --output results/data_analysis/ \
  --config configs/default.json
```

**Parameters:**
- `--input, -i`: Path to RNA dataset directory (required)
- `--output, -o`: Output directory (default: results/)
- `--max_samples`: Limit samples for quick analysis (optional)

#### Model Evaluation

```bash
python scripts/rna_model_evaluation.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/evaluation/ \
  --config configs/production.json
```

**Parameters:**
- `--input, -i`: Path to test dataset directory (required)
- `--checkpoint, -c`: Path to trained model checkpoint (.pth) (required)
- `--output, -o`: Output directory (default: results/)
- `--device`: Computing device ("auto", "cuda", "cpu")

---

## MCP Server Installation

### Option 1: Using fastmcp (Recommended)

```bash
# Install MCP server for Claude Code
fastmcp install src/server.py --name RDesign
```

### Option 2: Manual Installation for Claude Code

```bash
# Add MCP server to Claude Code
claude mcp add RDesign -- $(pwd)/env/bin/python $(pwd)/src/server.py

# Verify installation
claude mcp list
```

### Option 3: Configure in settings.json

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "RDesign": {
      "command": "/data1024/macromnex/runtime/rdesign_mcp/mcp-env/bin/python",
      "args": ["/data1024/macromnex/mcp/rdesign_mcp/src/server.py"],
      "env": {
        "RDESIGN_MODEL_PYTHON": "/data1024/macromnex/runtime/rdesign_mcp/env/bin/python",
        "RDESIGN_CHECKPOINT": "/data1024/macromnex/runtime/rdesign_mcp/work-fix/repo/RDesign/checkpoints/checkpoint.pth"
      }
    }
  }
}
```

---

## Using with Claude Code

After installing the MCP server, you can use it directly in Claude Code.

### Quick Start

```bash
# Start Claude Code
claude
```

### Example Prompts

#### Tool Discovery
```
What tools are available from RDesign?
```

#### Basic Usage
```
Use predict_rna_sequence_no_ss with pdb_file @examples/data/sample.pdb
```

#### With Configuration
```
Run analyze_rna_dataset on data directory with config @configs/production.json
```

#### Long-Running Tasks (Submit API)
```
Submit RNA sequence prediction for @examples/data/sample.pdb
Then check the job status
```

#### Batch Processing
```
Process these PDB files in batch:
- @examples/data/structure1.pdb
- @examples/data/structure2.pdb
- @examples/data/structure3.pdb
```

### Using @ References

In Claude Code, use `@` to reference files and directories:

| Reference | Description |
|-----------|-------------|
| `@examples/data/sample.pdb` | Reference a specific file |
| `@configs/default.json` | Reference a config file |
| `@results/` | Reference output directory |

---

## Using with Gemini CLI

### Configuration

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "RDesign": {
      "command": "/data1024/macromnex/runtime/rdesign_mcp/mcp-env/bin/python",
      "args": ["/data1024/macromnex/mcp/rdesign_mcp/src/server.py"],
      "env": {
        "RDESIGN_MODEL_PYTHON": "/data1024/macromnex/runtime/rdesign_mcp/env/bin/python",
        "RDESIGN_CHECKPOINT": "/data1024/macromnex/runtime/rdesign_mcp/work-fix/repo/RDesign/checkpoints/checkpoint.pth"
      }
    }
  }
}
```

### Example Prompts

```bash
# Start Gemini CLI
gemini

# Example prompts (same as Claude Code)
> What tools are available?
> Use predict_rna_sequence_no_ss with pdb_file examples/data/sample.pdb
```

---

## Available Tools

### Quick Operations (Sync API)

These tools return results immediately (< 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `predict_rna_sequence_with_ss` | Generate RNA sequences with secondary structure constraints | `pdb_file`, `ss_file`, `output_file`, `device`, `temperature` |
| `predict_rna_sequence_no_ss` | Generate RNA sequences from 3D structure only | `pdb_file`, `output_file`, `device`, `temperature` |
| `analyze_rna_dataset` | Load and analyze RNA datasets with statistics | `data_root`, `output_dir`, `max_samples` |
| `evaluate_rna_model` | Comprehensive model evaluation with metrics | `data_root`, `checkpoint_path`, `output_dir`, `device` |

### Long-Running Tasks (Submit API)

These tools return a job_id for tracking (> 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `submit_rna_sequence_prediction_with_ss` | Background RNA prediction with SS | `pdb_file`, `ss_file`, `output_dir`, `job_name` |
| `submit_rna_sequence_prediction_no_ss` | Background RNA prediction without SS | `pdb_file`, `output_dir`, `job_name` |
| `submit_rna_batch_evaluation` | Batch evaluation of multiple structures | `test_dir`, `ss_dir`, `output_dir`, `job_name` |
| `submit_batch_rna_prediction` | Batch prediction for multiple structures | `input_files`, `prediction_type`, `output_dir`, `job_name` |

### Job Management Tools

| Tool | Description |
|------|-------------|
| `get_job_status` | Check job progress and status |
| `get_job_result` | Get completed job results |
| `get_job_log` | View execution logs with tail support |
| `cancel_job` | Cancel running job |
| `list_jobs` | List all jobs with optional filtering |

### Utility Tools

| Tool | Description |
|------|-------------|
| `validate_rna_structure` | Validate PDB file format and content |
| `get_example_data` | Get available example datasets |
| `get_available_configs` | Get configuration file information |

---

## Examples

### Example 1: RNA Sequence Design

**Goal:** Generate RNA sequences that fold into a given 3D structure

**Using Script:**
```bash
python scripts/rna_sequence_design.py \
  --pdb examples/data/sample.pdb \
  --no-ss \
  --checkpoint "$RDESIGN_CHECKPOINT" \
  --output "$RDESIGN_TRUSTED_ROOT/macromnex/tmp/rdesign_mcp/sequence_design/" \
  --config configs/default.json
```

**Using MCP (in Claude Code):**
```
Use predict_rna_sequence_no_ss to process @examples/data/sample.pdb and save results to results/sequence_design/
```

**Expected Output:**
- Generated RNA sequences in JSON format
- Recovery rate and accuracy metrics
- Structural analysis report

### Example 2: Dataset Analysis

**Goal:** Analyze RNA structure dataset with comprehensive statistics

**Using Script:**
```bash
python scripts/rna_data_loading.py \
  --input data/RNAsolo/ \
  --output results/data_analysis/ \
  --config configs/production.json
```

**Using MCP (in Claude Code):**
```
Run analyze_rna_dataset on data/RNAsolo/ with config @configs/production.json
```

**Expected Output:**
- Dataset statistics (size, structure types, quality metrics)
- Analysis report in JSON format
- Summary visualizations (if enabled)

### Example 3: Batch Processing

**Goal:** Process multiple PDB structures at once

**Using Script:**
```bash
for f in examples/data/*.pdb; do
  python scripts/rna_sequence_design.py --input "$f" --output results/batch/
done
```

**Using MCP (in Claude Code):**
```
Submit batch RNA prediction for all PDB files in @examples/data/
```

**Expected Output:**
- Individual results for each structure
- Batch processing summary
- Combined analysis report

### Example 4: Model Evaluation

**Goal:** Evaluate a trained RDesign model's performance

**Using Script:**
```bash
python scripts/rna_model_evaluation.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/evaluation/ \
  --config configs/default.json
```

**Using MCP (in Claude Code):**
```
Use evaluate_rna_model with data_root "data/RNAsolo/" and checkpoint_path "repo/RDesign/checkpoints/checkpoint.pth"
```

**Expected Output:**
- Model accuracy metrics
- Classification results and confusion matrices
- Performance analysis report

---

## Demo Data

The `examples/data/` directory contains sample data for testing:

| File | Description | Use With |
|------|-------------|----------|
| `sample.pdb` | RNA structure file (201,829 bytes, 2,691 ATOM records) | All sequence design tools |

---

## Configuration Files

The `configs/` directory contains configuration templates:

| Config | Description | Parameters |
|--------|-------------|------------|
| `default.json` | Balanced default settings | Model hidden=128, k_neighbors=30, batch_size=1 |
| `production.json` | High-quality, comprehensive analysis | Enhanced accuracy settings, full analysis |
| `fast_eval.json` | Quick testing settings | Reduced samples, minimal analysis |
| `cpu_only.json` | CPU-only environments | Device="cpu", optimized for CPU |

### Config Example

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

---

## Troubleshooting

### Environment Issues

**Problem:** Environment not found
```bash
# Recreate the isolated environments without writing into the checkout
export RDESIGN_RUNTIME_ROOT=/data1024/macromnex/runtime/rdesign_mcp
bash quick_setup.sh
```

**Problem:** Import errors
```bash
# Verify installation
python -c "from src.server import mcp"
```

### MCP Issues

**Problem:** Server not found in Claude Code
```bash
# Check MCP registration
claude mcp list

# Re-add if needed
claude mcp remove RDesign
claude mcp add RDesign -- $(pwd)/env/bin/python $(pwd)/src/server.py
```

**Problem:** Tools not working
```bash
# Test server directly
python -c "
from src.server import mcp
print(list(mcp.list_tools().keys()))
"
```

**Expected Output:** Should show all 16 tools including `predict_rna_sequence_with_ss`, `get_job_status`, etc.

### Job Issues

**Problem:** Job stuck in pending
```bash
# Check job directory
ls -la jobs/

# View job log
cat jobs/<job_id>/job.log
```

**Problem:** Job failed
```
Use get_job_log with job_id "<job_id>" and tail 100 to see error details
```

### File Path Issues

**Problem:** PDB file not found
```bash
# Verify file exists
ls -la examples/data/sample.pdb

# Check file permissions
file examples/data/sample.pdb
```

**Problem:** Invalid PDB format
```
Use validate_rna_structure with pdb_file "examples/data/sample.pdb" to check format
```

---

## Development

### Running Tests

```bash
# Activate environment
mamba activate ./env

# Run integration tests
python tests/run_integration_tests.py
```

### Starting Dev Server

```bash
# Run MCP server in dev mode
fastmcp dev src/server.py
```

### Testing Individual Tools

```bash
# Test server import
python -c "from src.server import mcp; print('Server loaded successfully')"

# Test job manager
python -c "from src.jobs.manager import job_manager; print(job_manager.list_jobs())"

# Test script directly
python scripts/rna_sequence_design.py --help
```

---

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

---

## License

Based on RDesign research project for RNA sequence design and structure analysis.

## Credits

Based on [RDesign](https://github.com/A4Bio/RDesign) - RNA inverse folding with geometric deep learning


## GPU Execution Boundary


All GPU validation for this project must be launched through the exclusive queue:

```bash
RDESIGN_MODEL_PYTHON=/data1024/macromnex/runtime/rdesign_mcp/env/bin/python \
python3 /data1024/macromnex/runtime/gpu/with_gpu.py run \
  --project rdesign_mcp --profile rdesign_mcp --priority P0 --device 0 --timeout 3600 -- \
  /data1024/macromnex/runtime/rdesign_mcp/env/bin/python \
  scripts/rna_sequence_design.py --input data/RNAsolo --no-ss \
  --checkpoint "$RDESIGN_CHECKPOINT" --output /data1024/macromnex/evidence/rdesign_mcp/artifacts/gpu.json --device cuda
```

Do not invoke model scripts or Docker GPU containers directly. The MCP server itself only launches CPU-bound tool subprocesses; GPU execution is intentionally delegated to the scheduler in the verification harness.
