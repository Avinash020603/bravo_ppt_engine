"""`python -m app` starts the API with host/port from configuration (localhost by default)."""

import uvicorn

from app.core.config import get_settings

if __name__ == "__main__":
    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, log_level=s.log_level.lower(), access_log=True)
