# Web app: FastAPI backend + dashboard. The MCP server runs inside this container as a subprocess of the
# backend (stdio, no port), so it needs no service of its own.
# One stage on purpose: pure Python, no compile step, so a build stage would add nothing.
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY mcp_server/ mcp_server/
COPY index.html server.py ./

# readings file in a volume (docker-compose: web-data), owned by the unprivileged user
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV STATE_FILE=/data/history.json PYTHONUNBUFFERED=1

EXPOSE 8080
# same check as in docker-compose.yml, so the image is also healthy-checked with a plain docker run
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/history', timeout=3)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
