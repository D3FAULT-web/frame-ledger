import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine import MAX_BYTES, Invalid, audit, simulate

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
capacity = asyncio.Semaphore(2)
stats = {"active": 0, "completed": 0}


@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST" and request.headers.get(
        "origin", str(request.base_url).rstrip("/")
    ) != str(request.base_url).rstrip("/"):
        return HTMLResponse("Origin rejected", status_code=403)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})


@app.get("/health")
async def health():
    return {"ready": True}


@app.get("/activity", response_class=HTMLResponse)
async def activity():
    return f"{stats['active']} active · {stats['completed']} completed"


@app.post("/scan")
async def scan(request: Request, simulate_mode: bool = False):
    if capacity.locked():
        raise HTTPException(429, "Busy. Retry shortly.")
    async with capacity:
        stats["active"] += 1
        try:
            data = bytearray()
            async with asyncio.timeout(10):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > MAX_BYTES:
                        raise HTTPException(413, "Batch exceeds 1 MiB")
                    data.extend(chunk)
            if simulate_mode and data:
                raise HTTPException(400, "Choose one input mode")
            if (
                not simulate_mode
                and request.headers.get("content-type") != "application/x-ndjson"
            ):
                raise HTTPException(415, "Send application/x-ndjson")
            report = await audit(simulate() if simulate_mode else bytes(data))
            stats["completed"] += 1
            return report
        except TimeoutError as exc:
            raise HTTPException(408, "Upload timeout") from exc
        except ValueError as exc:
            raise HTTPException(
                422, str(exc) if isinstance(exc, Invalid) else "Invalid batch"
            ) from exc
        finally:
            stats["active"] -= 1
