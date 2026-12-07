FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
COPY checkins.py messages.py main.py /app/
# HOME holds git's config and the clone; it is the mounted /data volume.
ENV HOME=/data PYTHONUNBUFFERED=1
CMD ["python", "/app/main.py"]
