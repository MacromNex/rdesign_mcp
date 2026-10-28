#!/bin/bash
# Reproducible RDesign MCP setup. All generated state stays outside the repo.
set -euo pipefail
cd "$(dirname "$0")"

ROOT="${RDESIGN_RUNTIME_ROOT:-/data1024/macromnex/runtime/rdesign_mcp}"
MODEL_ENV="${RDESIGN_MODEL_ENV:-$ROOT/env}"
MCP_ENV="${RDESIGN_MCP_ENV:-$ROOT/mcp-env}"
MICROMAMBA="${MICROMAMBA:-$ROOT/tools/micromamba}"
CONDA_CHANNEL="${CONDA_CHANNEL:-https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/conda-forge}"
PIP_INDEX="${PIP_INDEX:-https://pypi.tuna.tsinghua.edu.cn/simple}"

mkdir -p "$ROOT/tools"
if [ ! -x "$MICROMAMBA" ]; then
  MICROMAMBA_VERSION="${MICROMAMBA_VERSION:-2.10.0-0}"
  MICROMAMBA_URL="${MICROMAMBA_URL:-https://github.com/mamba-org/micromamba-releases/releases/download/${MICROMAMBA_VERSION}/micromamba-linux-64}"
  MICROMAMBA_SHA256="${MICROMAMBA_SHA256:-701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd}"
  curl --fail --location --retry 2 --connect-timeout 30 --max-time 600 \
    --output "$MICROMAMBA.tmp" "$MICROMAMBA_URL"
  echo "$MICROMAMBA_SHA256  $MICROMAMBA.tmp" | sha256sum --check --status
  mv "$MICROMAMBA.tmp" "$MICROMAMBA"
  chmod 0755 "$MICROMAMBA"
fi

export MAMBA_ROOT_PREFIX="${MAMBA_ROOT_PREFIX:-$ROOT/mamba-root}"
export MAMBA_PKGS_DIRS="${MAMBA_PKGS_DIRS:-$ROOT/mamba-pkgs}"

if [ ! -x "$MODEL_ENV/bin/python" ]; then
  "$MICROMAMBA" create -y -p "$MODEL_ENV" -c "$CONDA_CHANNEL" --override-channels \
    python=3.9.9 pip numpy=1.22.0 scipy=1.8.0 pandas=1.3.5 \
    scikit-learn=1.0.2 pyyaml=6.0 tqdm=4.62.3 biopython=1.80 cudatoolkit=11.3.1
fi
"$MODEL_ENV/bin/python" -m pip install --index-url https://download.pytorch.org/whl/cu113 \
  'torch==1.11.0+cu113' 'torchvision==0.12.0+cu113' 'torchaudio==0.11.0'
"$MODEL_ENV/bin/python" -m pip install --find-links https://data.pyg.org/whl/torch-1.11.0+cu113.html \
  --extra-index-url "$PIP_INDEX" 'torch-scatter==2.0.9' 'torch-sparse==0.6.14' \
  'torch-cluster==1.6.0' 'torch-spline-conv==1.2.1' 'torch-geometric==2.0.4'

if [ ! -x "$MCP_ENV/bin/python" ]; then
  "$MICROMAMBA" create -y -p "$MCP_ENV" -c "$CONDA_CHANNEL" --override-channels python=3.10 pip
fi
"$MCP_ENV/bin/python" -m pip install --index-url "$PIP_INDEX" 'fastmcp==2.14.5' 'loguru>=0.7'

echo "Model environment: $MODEL_ENV"
echo "MCP environment:   $MCP_ENV"
echo "Export RDESIGN_MODEL_PYTHON=$MODEL_ENV/bin/python before starting the server."
