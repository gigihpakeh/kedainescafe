"""Entry point for uvicorn (local, Docker, VPS) and Vercel."""

from .factory import create_app

app = create_app()
