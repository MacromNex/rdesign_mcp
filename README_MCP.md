# RDesign MCP Server

MCP (Model Context Protocol) server providing tools for RNA sequence design and structure analysis using the RDesign framework.

## 🚀 Quick Start

### Installation

```bash
# Activate environment (prefer mamba over conda)
mamba activate ./env  # or: conda activate ./env

# Install MCP dependencies (if not already installed)
pip install fastmcp loguru
```

### Usage

#### With Claude Desktop
Add to Claude Desktop configuration:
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

#### With fastmcp CLI
```bash
fastmcp install claude-code src/server.py
```

#### Development Mode
```bash
fastmcp dev src/server.py
```

## 🛠️ Available Tools

### 🚀 Quick Operations (Sync API)
These tools return results immediately for fast operations:

| Tool | Description | Runtime | Input |
|------|-------------|---------|-------|
| `predict_rna_sequence_with_ss` | Generate RNA sequences with secondary structure constraints | ~30 sec - 2 min | PDB + SS files |
| `predict_rna_sequence_no_ss` | Generate RNA sequences from 3D structure only | ~30 sec - 2 min | PDB file |
| `analyze_rna_dataset` | Analyze RNA datasets with comprehensive statistics | ~5 sec | Dataset directory |
| `evaluate_rna_model` | Comprehensive model evaluation with metrics | ~2 min | Test data + model |

### 🔄 Long-Running Tasks (Submit API)
These tools return a job_id for tracking background operations:

| Tool | Description | Runtime | Batch Support |
|------|-------------|---------|---------------|
| `submit_rna_sequence_prediction_with_ss` | Background RNA prediction with SS constraints | Variable | ✅ Yes |
| `submit_rna_sequence_prediction_no_ss` | Background RNA prediction | Variable | ✅ Yes |
| `submit_rna_batch_evaluation` | Batch evaluation of multiple structures | >10 min | ✅ Yes |
| `submit_batch_rna_prediction` | Batch prediction for multiple structures | Variable | ✅ Yes |

### 📋 Job Management
| Tool | Description |
|------|-------------|
| `get_job_status` | Check job progress and status |
| `get_job_result` | Get results when completed |
| `get_job_log` | View execution logs |
| `cancel_job` | Cancel running job |
| `list_jobs` | List all jobs with optional filtering |

### 🔧 Utility Tools
| Tool | Description |
|------|-------------|
| `validate_rna_structure` | Validate PDB file format and content |
| `get_example_data` | Get information about available test datasets |
| `get_available_configs` | Get available configuration options |

## 🎯 Workflow Examples

### Quick Analysis (Sync)
```
Use validate_rna_structure with pdb_file "examples/data/sample.pdb"
→ Validate input structure

Use analyze_rna_dataset with data_root "data/RNAsolo/"
→ Get dataset statistics immediately

Use predict_rna_sequence_no_ss with pdb_file "examples/data/sample.pdb"
→ Generate RNA sequence immediately
```

### Long-Running Prediction (Async)
```
1. Submit: Use submit_rna_sequence_prediction_with_ss with pdb_file "data/complex.pdb" and ss_file "data/complex.npy"
   → Returns: {"job_id": "abc12345", "status": "submitted"}

2. Monitor: Use get_job_status with job_id "abc12345"
   → Returns: {"status": "running", "started_at": "2024-12-25T10:30:00"}

3. Check progress: Use get_job_log with job_id "abc12345"
   → Returns: Recent log lines showing progress

4. Get result: Use get_job_result with job_id "abc12345"
   → Returns: {"status": "success", "result": {"sequences": [...], "recovery_rate": 0.85}}
```

### Batch Processing
```
Use submit_batch_rna_prediction with input_files ["struct1.pdb", "struct2.pdb", "struct3.pdb"] and prediction_type "no_ss"
→ Processes all structures in a single background job
→ Monitor progress with get_job_status
→ Retrieve all results when completed
```

## 🔧 Configuration

### Available Configurations

The server supports multiple configuration files in the `configs/` directory:

| Config File | Description | Use Case |
|-------------|-------------|----------|
| `default.json` | Balanced default settings | General use |
| `production.json` | High-quality, comprehensive analysis | Production workflows |
| `fast_eval.json` | Quick testing settings | Development/CI |
| `cpu_only.json` | CPU-only environments | No CUDA available |

### Configuration Example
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

## 🧪 Development

### Testing
```bash
# Test basic functionality
python tests/run_integration_tests.py

# Test server startup
fastmcp dev src/server.py

# Test with MCP inspector
npx @anthropic/mcp-inspector src/server.py
```

### Project Structure
```
src/
├── server.py              # Main MCP server entry point
├── jobs/
│   ├── manager.py         # Job queue management
│   └── __init__.py
└── tools/
    └── __init__.py

scripts/                   # Clean, MCP-ready scripts
├── rna_sequence_design.py
├── rna_data_loading.py
├── rna_model_evaluation.py
└── lib/                   # Shared utilities

configs/                   # Configuration files
├── default.json
├── production.json
├── fast_eval.json
└── cpu_only.json

examples/data/             # Example datasets
reports/                   # Documentation
```

## ⚡ Performance

### Memory Requirements
- **Low**: Dataset analysis (~1GB RAM)
- **Medium**: Single sequence prediction (~2GB RAM)
- **High**: Batch evaluation (~2.5GB RAM)

### Optimization Tips
1. **GPU Acceleration**: Use `device: 0` for 5-10x speedup
2. **Batch Processing**: Use batch tools for multiple structures
3. **Fast Configs**: Use `fast_eval.json` for development
4. **Async Jobs**: Use submit tools for long-running tasks

## 📋 Requirements

### Core Dependencies
```
fastmcp>=2.14.0
loguru>=0.7.0
torch>=1.11.0
numpy>=1.20.0
scikit-learn>=1.0.0
```

### Optional Dependencies (for full functionality)
```
torch-geometric>=2.0.0
rdkit-pypi
seaborn
matplotlib
```

## 🐛 Troubleshooting

### Common Issues

**1. Server won't start**
```bash
# Check dependencies
mamba run -p ./env pip list | grep -E "fastmcp|loguru"

# Test import
mamba run -p ./env python -c "import sys; sys.path.insert(0, 'src'); from server import mcp; print('OK')"
```

**2. CUDA out of memory**
```bash
# Use CPU mode
Use tools with device -1 for CPU computation
```

**3. Job not found**
```bash
# List all jobs
Use list_jobs to see available job IDs
```

**4. File not found errors**
```bash
# Validate paths
Use validate_rna_structure to check file format
Use get_example_data to see available test files
```

### Error Response Format
All tools return structured errors:
```json
{
  "status": "error",
  "error": "Detailed error message",
  "error_type": "FileNotFoundError"
}
```

## 📚 Documentation

- **Complete Tool Reference**: `reports/step6_mcp_tools.md`
- **Script Documentation**: `scripts/README.md`
- **Configuration Guide**: `configs/` directory
- **Examples**: `examples/` directory

## 🔗 Related

- **Original Repository**: RDesign framework for RNA sequence design
- **Step 5 Scripts**: Clean, self-contained scripts in `scripts/` directory
- **FastMCP Framework**: https://github.com/anthropic-ai/fastmcp

---

**Version**: 1.0.0
**Last Updated**: December 25, 2024
**Status**: Production Ready ✅

For detailed tool documentation, see `reports/step6_mcp_tools.md`.