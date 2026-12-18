FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PILOT_MODE=demo
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-live.txt && useradd -m -u 10001 pilot
COPY pilot/ ./pilot/
COPY skills/ ./skills/
COPY run_mcp.py brand.example.json brief.example.json ./
RUN mkdir assets data && chown -R pilot:pilot /app
USER pilot
CMD ["python","-m","pilot","worker"]
