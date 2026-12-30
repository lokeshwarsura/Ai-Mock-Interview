import os
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    # Restarting on every saved file would cut people off in the middle of an interview, so it is only on when asked for.
    root = Path(__file__).resolve().parent
    port = os.getenv("PORT")  # Set by a host such as Render, which also needs the server open to the outside.
    uvicorn.run("backend.app.main:app", host="0.0.0.0" if port else "127.0.0.1", port=int(port or 8001), app_dir=str(root),
                reload=os.getenv("RELOAD") == "1", reload_dirs=[str(root / "backend")])
