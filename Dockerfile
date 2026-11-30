FROM condaforge/miniforge3:24.11.3-2

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Single env at /app/env: the server imports the scripts (torch, torch_scatter) in-process,
# and the job manager launches scripts with a bare "python" (resolved via PATH).
# Locally these were split across env/ (server) and env_py3.9/ (torch 1.11).
RUN mamba create -y -p /app/env python=3.10 pip && mamba clean -afy
RUN /app/env/bin/pip install --no-cache-dir \
      torch==2.4.1 --index-url https://download.pytorch.org/whl/cu121
RUN /app/env/bin/pip install --no-cache-dir \
      torch-scatter==2.1.2 -f https://data.pyg.org/whl/torch-2.4.0+cu121.html
# RDesign uses np.int (removed in numpy 1.24), so numpy is pinned to 1.23.x (local env_py3.9 had 1.22)
RUN /app/env/bin/pip install --no-cache-dir \
      fastmcp==2.14.1 "mcp<2" pydantic-settings loguru numpy==1.23.5 pandas==2.2.3 \
      scikit-learn==1.5.2 "scipy<1.12" tqdm

# RDesign source + checkpoint (checkpoints/checkpoint.pth, 5 MB, is tracked in git), pinned commit
ARG RDESIGN_COMMIT=12716159363cbcfc582573032c5ec2015d14d92c
RUN for i in 1 2 3; do git clone https://github.com/A4Bio/RDesign /app/repo/RDesign && break || (rm -rf /app/repo/RDesign; sleep 5); done \
    && git -C /app/repo/RDesign checkout ${RDESIGN_COMMIT} \
    && rm -rf /app/repo/RDesign/.git \
    && ls -la /app/repo/RDesign/checkpoints/checkpoint.pth

COPY --chmod=a+rX src/ ./src/
COPY --chmod=a+rX scripts/ ./scripts/
COPY --chmod=a+rX configs/ ./configs/
COPY --chmod=a+rX examples/ ./examples/
COPY --chmod=a+rX data/ ./data/

RUN mkdir -p /app/jobs /app/results /app/tmp \
    && chmod a+rwx /app/jobs /app/results /app/tmp

ENV HOME=/tmp \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torch_cache \
    RDESIGN_TRUSTED_ROOT=/ \
    RDESIGN_MODEL_PYTHON=/app/env/bin/python \
    PATH=/app/env/bin:$PATH
ENTRYPOINT []
CMD ["/app/env/bin/python", "src/server.py"]
