FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 \
    && pip install --no-cache-dir -r requirements.txt

COPY brickyard ./brickyard

# Pixeltable runs an embedded Postgres, which refuses to start as root.
RUN useradd --create-home --uid 1000 brick
USER brick

# /data is the brickyard root on the host drive. The Docker instance keeps its own
# Pixeltable home so it never shares a Postgres data dir with a native run.
ENV BRICKYARD_ROOT=/data \
    PIXELTABLE_HOME=/data/pxt-docker \
    HF_HOME=/data/models/hf \
    TORCH_HOME=/data/models/torch \
    PYTHONUNBUFFERED=1

EXPOSE 8790
CMD ["python", "-m", "brickyard", "web", "--host", "0.0.0.0", "--port", "8790"]
