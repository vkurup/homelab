FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir pyyaml==6.0.3
COPY checkins.py messages.py house.py main.py /app/
# HOME holds git's config and the clones; it is the mounted /data volume.
ENV HOME=/data PYTHONUNBUFFERED=1
CMD ["python", "/app/main.py"]
