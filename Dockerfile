# AgriVision_Ai inference backend: CPU-only image for cloud hosting
# (fits Render's free 512 MB instance).
#
# Build:  docker build -t agrivision-backend .
# Run:    docker run --rm -p 8000:8000 agrivision-backend
#         (add -e AGRIVISION_LLM_PROVIDER=gemini -e GEMINI_API_KEY=... for real reports)

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # One vCPU in the cloud: stop torch from spawning a thread per host core.
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    # Fewer glibc malloc arenas: keeps resident memory near what Python
    # actually uses, which matters under Render's 512 MB free limit.
    MALLOC_ARENA_MAX=2 \
    MALLOC_TRIM_THRESHOLD_=131072 \
    AGRIVISION_DEVICE=cpu

# opencv-python (a grad-cam dependency) needs these shared libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only torch first, so nothing later pulls the multi-GB CUDA build.
RUN pip install --index-url https://download.pytorch.org/whl/cpu \
    torch==2.13.0 torchvision==0.28.0

COPY requirements-deploy.txt .
RUN pip install -r requirements-deploy.txt

# Only what the API imports at runtime.
COPY configs/ configs/
COPY backend/ backend/
COPY models/ models/
COPY data/transforms.py data/transforms.py
COPY outputs/checkpoints/best.pt outputs/checkpoints/best.pt
# The training checkpoint also holds optimizer state the API never uses.
# Keep only the weights (and the epoch/accuracy the log prints), so loading
# the model at startup needs less memory. Only the copy inside the image
# changes; best.pt in git stays as it is.
RUN python -c "import torch; p = 'outputs/checkpoints/best.pt'; \
c = torch.load(p, map_location='cpu'); \
torch.save({k: c[k] for k in ('model_state_dict', 'epoch', 'best_acc') if k in c}, p)"
COPY deploy/class_names.txt deploy/class_names.txt

# The backend reads class order from datasets/train's folder names (as
# ImageFolder did in training). Empty folders give the same sorted order
# without shipping the dataset. deploy/class_names.txt must match the names
# in the training datasets/train exactly.
RUN python -c "import pathlib; root = pathlib.Path('datasets/train'); \
names = [n for n in pathlib.Path('deploy/class_names.txt').read_text().splitlines() if n]; \
[(root / n).mkdir(parents=True, exist_ok=True) for n in names]; \
assert len(names) == 28, len(names)"

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000

# One worker: the model and the feedback file live in this one process.
# Hosts such as Render pass the port to listen on in $PORT; 8000 otherwise.
CMD ["sh", "-c", "exec uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
