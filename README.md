# RDesign MCP

**RNA inverse folding (structure-to-sequence design) and model evaluation via Docker**

An MCP (Model Context Protocol) server wrapping RDesign, a geometric deep learning model that designs RNA sequences for a target 3D structure. The RDesign checkpoint is baked into the image:
- Design RNA sequences from a 3D structure, with or without secondary-structure constraints
- Evaluate the RDesign model on a structure dataset (sequence recovery and accuracy metrics)
- Analyze RNA structure datasets (lengths, composition, statistics)
- Validate RNA PDB files before use
- Background job submission and tracking for batch work

## Quick Start with Docker

### Approach 1: Pull Pre-built Image from GitHub
```bash
docker pull ghcr.io/macromnex/rdesign_mcp:latest
claude mcp add rdesign -- docker run -i --rm --user `id -u`:`id -g` --gpus all --ipc=host -v `pwd`:`pwd` ghcr.io/macromnex/rdesign_mcp:latest
```

### Approach 2: Build Docker Image Locally
```bash
git clone https://github.com/MacromNex/rdesign_mcp.git
cd rdesign_mcp
docker build -t rdesign_mcp:latest .
claude mcp add rdesign -- docker run -i --rm --user `id -u`:`id -g` --gpus all --ipc=host -v `pwd`:`pwd` rdesign_mcp:latest
```

**Note:** Run from your project directory; `` `pwd` `` is mounted so the server can read your inputs and write outputs.
Use absolute paths under that directory for input and output files.

**Docker notes:** The RDesign checkpoint (`repo/RDesign/checkpoints/checkpoint.pth`) is baked into the image. Datasets are not: put an RNAsolo-format dataset directory (containing `test_data.pt`) under your project directory and pass its absolute path. Tools run on CPU by default; `--gpus all` lets `device="cuda"`/`device=0` use the GPU. In the container the checkpoint path is `/app/repo/RDesign/checkpoints/checkpoint.pth`.

**Requirements:**
- Docker (NVIDIA runtime only needed if you want GPU acceleration)
- Claude Code installed

**About the Docker Flags:**
- `-i` — Interactive mode for Claude Code
- `--rm` — Automatically remove container after exit
- `` --user `id -u`:`id -g` `` — Runs the container as your current user, so output files are owned by you (not root)
- `--gpus all` — Grants access to all available GPUs
- `--ipc=host` — Uses host IPC namespace for better performance
- `-v` — Mounts your project directory so the container can access your data

---

## Verify Installation

After adding the MCP server, you can verify it's working:

```bash
# List registered MCP servers
claude mcp list

# You should see 'rdesign' in the output
```

In Claude Code, you can now use all 16 RDesign tools:
- `predict_rna_sequence_with_ss` — Generate an RNA sequence from a 3D structure with secondary-structure constraints
- `predict_rna_sequence_no_ss` — Generate an RNA sequence from a 3D structure only
- `analyze_rna_dataset` — Load and analyze RNA structure datasets with summary statistics
- `evaluate_rna_model` — Evaluate RDesign models with detailed metrics
- `validate_rna_structure` — Validate RNA structure file format and content
- `get_example_data` — List available example datasets for testing
- `get_available_configs` — List available configuration files
- `submit_rna_sequence_prediction_with_ss` — Submit sequence generation with secondary structure as a background job
- `submit_rna_sequence_prediction_no_ss` — Submit sequence generation without secondary structure as a background job
- `submit_rna_batch_evaluation` — Submit batch RNA sequence evaluation as a background job
- `submit_batch_rna_prediction` — Submit batch sequence prediction for multiple structures
- `get_job_status` — Get the status of a submitted job
- `get_job_result` — Get the results of a completed job
- `get_job_log` — Get log output from a running or completed job
- `cancel_job` — Cancel a running job
- `list_jobs` — List all submitted jobs

---

## Next Steps

- **Detailed documentation**: See [detail.md](detail.md) for comprehensive guides on:
  - Local conda environment setup (alternative to Docker)
  - Standalone scripts for data loading, sequence design, and model evaluation
  - Full tool reference and example prompts
  - Demo data and configuration files
  - Performance considerations and development notes

---

## Usage Examples

Once registered, you can use the RDesign tools directly in Claude Code. Here are some common workflows:

### Example 1: Model Evaluation on RNAsolo

```
Use evaluate_rna_model with data_root /path/to/data/RNAsolo and checkpoint_path /app/repo/RDesign/checkpoints/checkpoint.pth on device cuda, save results to /path/to/results/eval/, and report the mean sequence recovery and the five best- and worst-recovered structures.
```

### Example 2: Dataset Analysis

```
Use analyze_rna_dataset on /path/to/data/RNAsolo with max_samples 50 and output_dir /path/to/results/dataset_stats/. Summarize the length distribution and nucleotide composition.
```

### Example 3: Structure File Validation

```
I have an RNA structure at /path/to/rna.pdb. Use validate_rna_structure to check that it is a readable PDB file with ATOM records and report the atom count.
```

---

## Troubleshooting

**Docker not found?**
```bash
docker --version  # Install Docker if missing
```

**GPU not accessible?**
- Ensure NVIDIA Docker runtime is installed
- Check with `docker run --gpus all ubuntu nvidia-smi`
- Tools also run on CPU; GPU is optional

**Claude Code not found?**
```bash
# Install Claude Code
npm install -g @anthropic-ai/claude-code
```

**Sequence design tools fail (`./test_data.pt` not found)?**
- Known limitation: `predict_rna_sequence_with_ss` and `predict_rna_sequence_no_ss` ignore the `pdb_file`/`ss_file` arguments and fail with "No such file or directory: './test_data.pt'". Sequence design for a custom structure does not currently work through this server.

**`submit_*` jobs exit with "unrecognized arguments"?**
- Known limitation: all `submit_*` tools pass command-line flags the underlying scripts do not accept, so the jobs fail immediately. Use the synchronous `evaluate_rna_model` and `analyze_rna_dataset` tools instead.

**Paths inside the container**
- The baked checkpoint is at `/app/repo/RDesign/checkpoints/checkpoint.pth`. Datasets (a directory with `test_data.pt`), your own files and outputs must be under the mounted project directory.

---

## License

Based on [RDesign](https://github.com/A4Bio/RDesign) — Apache 2.0
