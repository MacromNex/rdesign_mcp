# RDesign MCP Scripts

This directory contains clean, minimal, MCP-ready scripts extracted from the verified RDesign use cases. These scripts are designed to be self-contained, dependency-minimal, and easily wrapped as Model Context Protocol (MCP) tools.

## Overview

| Script | Purpose | Input | Output | Status |
|--------|---------|-------|--------|--------|
| `rna_sequence_design.py` | Design RNA sequences from tertiary structures | PDB structures, model checkpoint | RNA sequences + metrics | ✅ Ready |
| `rna_data_loading.py` | Load and analyze RNA datasets | Dataset directories | Analysis reports | ✅ Ready |
| `rna_model_evaluation.py` | Comprehensive model evaluation | Test data, model checkpoint | Detailed metrics | ✅ Ready |

## Design Principles

These scripts follow strict design principles for MCP compatibility:

### ✅ Minimal Dependencies
- Only essential packages (numpy, torch, sklearn)
- No heavy imports at module level
- Lazy loading of repo-specific components
- Graceful degradation when components unavailable

### ✅ Self-Contained
- Inlined utility functions where possible
- Embedded configuration with sensible defaults
- Independent execution without cross-dependencies
- Clear error messages and validation

### ✅ MCP-Ready Architecture
- Single main function per script with clear signature
- JSON-serializable inputs/outputs
- Comprehensive return dictionaries
- Standardized error handling

### ✅ Configuration-Driven
- External config file support
- Override parameters via CLI
- Multiple preset configurations available
- Environment-specific settings

## Quick Start

### 1. RNA Sequence Design
```bash
# Basic usage
python scripts/rna_sequence_design.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/design.json

# With custom config
python scripts/rna_sequence_design.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/design.json \
  --config configs/production.json

# CPU-only mode
python scripts/rna_sequence_design.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/design.json \
  --device cpu
```

### 2. Data Loading and Analysis
```bash
# Analyze RNAsolo dataset
python scripts/rna_data_loading.py \
  --input data/RNAsolo/ \
  --output results/data_analysis/

# Quick analysis with limited samples
python scripts/rna_data_loading.py \
  --input data/RNAsolo/ \
  --output results/data_analysis/ \
  --max_samples 100
```

### 3. Model Evaluation
```bash
# Comprehensive evaluation
python scripts/rna_model_evaluation.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/evaluation/

# Fast evaluation without detailed analysis
python scripts/rna_model_evaluation.py \
  --input data/RNAsolo/ \
  --checkpoint repo/RDesign/checkpoints/checkpoint.pth \
  --output results/evaluation/ \
  --config configs/fast_eval.json
```

## Configuration

### Available Configurations

| Config File | Description | Use Case |
|-------------|-------------|----------|
| `configs/default.json` | Balanced default settings | General use |
| `configs/production.json` | High-quality, comprehensive | Production analysis |
| `configs/fast_eval.json` | Quick testing | Development/CI |
| `configs/cpu_only.json` | CPU-only environments | No CUDA available |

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

## Function Signatures

### RNA Sequence Design
```python
def run_rna_sequence_design(
    data_root: Union[str, Path],
    checkpoint_path: Union[str, Path],
    output_file: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """Design RNA sequences from tertiary structures."""
```

**Returns:**
- `results`: List of design results per structure
- `summary`: Overall statistics (recovery, perplexity)
- `output_file`: Path to saved results
- `metadata`: Execution metadata

### RNA Data Loading
```python
def run_rna_data_loading(
    data_root: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """Load and analyze RNA datasets."""
```

**Returns:**
- `datasets`: Analysis results for each dataset
- `summary`: Overall summary statistics
- `output_dir`: Path to output directory
- `metadata`: Execution metadata

### RNA Model Evaluation
```python
def run_rna_model_evaluation(
    data_root: Union[str, Path],
    checkpoint_path: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """Comprehensive model evaluation with detailed metrics."""
```

**Returns:**
- `summary`: Overall evaluation metrics
- `classification`: Detailed classification metrics
- `batch_results`: Per-batch detailed results
- `output_dir`: Path to output directory
- `metadata`: Execution metadata

## Shared Library

The `lib/` directory contains common utilities:

- `common.py`: Device setup, seeding, configuration
- `rna_utils.py`: RNA sequence analysis and processing
- `repo_interface.py`: Lazy loading of RDesign components

### Usage
```python
from lib import set_seed, setup_device, analyze_nucleotide_composition
from lib.repo_interface import get_rdesign_components
```

## Error Handling

All scripts provide comprehensive error handling:

```python
# Path validation
if not data_root.exists():
    raise FileNotFoundError(f"Data root not found: {data_root}")

# Graceful component loading
try:
    RDesign, load_data = get_rdesign_components()
except ImportError as e:
    raise ImportError(f"Cannot load RDesign modules: {e}")

# Device compatibility
device = setup_device('auto')  # Falls back to CPU if CUDA unavailable
```

## Performance Considerations

### Memory Usage
- **Low**: Data loading (~1GB RAM)
- **Medium**: Sequence design (~2GB RAM)
- **High**: Model evaluation (~2.5GB RAM)

### Runtime
- **Data Loading**: ~5 seconds
- **Sequence Design**: ~30 seconds (223 structures)
- **Model Evaluation**: ~2 minutes (comprehensive analysis)

### Optimization Tips
1. **GPU Acceleration**: Use `--device cuda` for 5-10x speedup
2. **Batch Size**: Increase for better GPU utilization
3. **Fast Configs**: Use `fast_eval.json` for development
4. **Memory**: Monitor usage with large datasets

## Dependencies

### Core Requirements
```
torch>=1.11.0
numpy>=1.20.0
scikit-learn>=1.0.0
```

### Optional (for RDesign repo)
```
torch-geometric>=2.0.0
rdkit-pypi
seaborn  # For visualization
matplotlib  # For plotting
```

### Installation
```bash
# Core dependencies (always required)
pip install torch numpy scikit-learn

# Optional dependencies (if using full repo features)
pip install torch-geometric rdkit-pypi seaborn matplotlib
```

## Testing

### Syntax Validation
```bash
python -m py_compile scripts/rna_sequence_design.py
python -m py_compile scripts/rna_data_loading.py
python -m py_compile scripts/rna_model_evaluation.py
```

### CLI Interface Testing
```bash
python scripts/rna_sequence_design.py --help
python scripts/rna_data_loading.py --help
python scripts/rna_model_evaluation.py --help
```

### Repository Availability Check
```python
from lib.repo_interface import check_repo_availability
status = check_repo_availability()
print(f"RDesign repo available: {status['repo_path_exists']}")
```

## MCP Integration

These scripts are designed for easy MCP tool wrapping:

```python
# Example MCP tool wrapper
async def rna_sequence_design_tool(
    data_root: str,
    checkpoint_path: str,
    config_name: str = "default"
) -> dict:
    """MCP tool for RNA sequence design."""
    from scripts.rna_sequence_design import run_rna_sequence_design
    from scripts.lib.common import load_config

    config = load_config(f"configs/{config_name}.json")

    result = run_rna_sequence_design(
        data_root=data_root,
        checkpoint_path=checkpoint_path,
        config=config
    )

    return result
```

## Troubleshooting

### Common Issues

**1. ImportError: Cannot load RDesign modules**
```bash
# Ensure RDesign repo is available
ls repo/RDesign/
# Check components
python -c "from lib.repo_interface import check_repo_availability; print(check_repo_availability())"
```

**2. CUDA out of memory**
```bash
# Use CPU mode
python script.py --device cpu

# Or smaller batch size
python script.py --batch_size 1
```

**3. FileNotFoundError: Data not found**
```bash
# Download required data
# See repo documentation for data download instructions
```

**4. Tensor conversion errors**
- These have been fixed in all scripts with enhanced `to_device()` functions
- Scripts handle both numpy arrays and PyTorch tensors automatically

### Support

For issues specific to these scripts:
1. Check the error message and validation
2. Verify input paths and file formats
3. Test with minimal configurations
4. Review the original use cases in `examples/`

For RDesign repository issues:
- See the original RDesign documentation
- Check the Step 4 execution report for known fixes

---

**Last Updated**: December 25, 2024
**Version**: 1.0.0
**Status**: Production Ready ✅