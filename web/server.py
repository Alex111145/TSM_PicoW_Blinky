"""Start the web app: python web/server.py  (same as: cd web && uvicorn app.main:app --port 8080)."""
import os
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("HTTP_PORT", 8080))
    print(f"Dashboard on http://localhost:{port}")
    uvicorn.run("app.main:app", host=os.environ.get("HTTP_HOST", "0.0.0.0"), port=port,
                app_dir=str(Path(__file__).resolve().parent))
