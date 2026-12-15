FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-training.txt requirements-training-fast.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install --index-url https://download.pytorch.org/whl/cpu -r requirements-training.txt \
    && python -m pip install -r requirements-training-fast.txt

COPY training/ ./training/
COPY scripts/fetch_actions_checkpoint.py scripts/start_render.sh ./scripts/
RUN chmod +x ./scripts/start_render.sh

EXPOSE 10000

ENTRYPOINT ["sh", "./scripts/start_render.sh"]
