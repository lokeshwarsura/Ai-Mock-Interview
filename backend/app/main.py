from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import matching, talk
from .config import ALLOWED_ORIGINS
from .database import Base, engine
from .routers import auth, interviews, resumes

Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    for job in (matching.warm_up, talk.start):  # Loading takes a few seconds; don't hold up the start.
        Thread(target=job, daemon=True).start()
    yield
    talk.stop()


app = FastAPI(title="Interview practice API", version="3.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def readable_validation_error(_request: Request, exc: RequestValidationError):
    """One plain sentence, without echoing the input (it may hold a password)."""
    first = exc.errors()[0]
    if first["type"] == "value_error":
        message = first["msg"].removeprefix("Value error, ")
    else:
        message = f"Check the {str(first['loc'][-1]).replace('_', ' ')} field and try again."
    return JSONResponse({"detail": message}, status_code=422)


for router in (auth.router, resumes.router, interviews.router):
    app.include_router(router, prefix="/api")


@app.get("/")
def health():
    return {"status": "online"}
