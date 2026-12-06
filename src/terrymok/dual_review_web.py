"""Local browser sessions for independent votes and disagreement resolution."""

import argparse
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from terrymok.dual_review import assignments, resolve, settings, vote
from terrymok.dual_review_ui import HTML
from terrymok.review import database
from terrymok.site_pages import install_information_pages


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str = Field(min_length=1, max_length=200)
    reason: str | None = Field(default=None, max_length=2000)


def create_app(db_path, reviewer):
    """Bind a local session to one configured identity, never to client input."""
    with database(db_path) as db:
        config = settings(db)
    if reviewer in config["reviewers"]:
        role = "reviewer"
    elif reviewer == config["adjudicator"]:
        role = "adjudicator"
    else:
        raise ValueError("Session identity is not assigned to this queue")
    app = FastAPI(title="TerryMok independent review")
    install_information_pages(app)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        response = None
        if request.method not in ("GET", "HEAD"):
            if request.headers.get("x-review-client") != "local-ui":
                response = HTMLResponse("Local review header required", status_code=403)
            origin = request.headers.get("origin")
            if origin and origin != str(request.base_url).rstrip("/"):
                response = HTMLResponse("Cross-origin request rejected", status_code=403)
        if response is None:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/", response_class=HTMLResponse)
    def index():
        return HTML

    @app.get("/items")
    def items(after: int = Query(default=0, ge=0)):
        with database(db_path) as db:
            rows = assignments(db, reviewer, after=after, limit=20)
        # Do not expose counts, prior votes, results or history to labelers.
        return {"items": rows, "labels": config["labels"], "role": role}

    @app.post("/items/{item_id}")
    def decide(item_id: int, decision: Decision):
        if item_id < 1:
            raise HTTPException(422, "Positive item ID required")
        try:
            with database(db_path) as db:
                if role == "reviewer":
                    if decision.reason is not None:
                        raise ValueError("Reason is only used for resolution")
                    return vote(db, item_id, reviewer, decision.label)
                if decision.reason is None or not decision.reason.strip():
                    raise ValueError("Resolution reason required")
                return resolve(db, item_id, reviewer, decision.label, decision.reason)
        except ValueError:
            raise HTTPException(
                409, "Decision unavailable or invalid. Refresh your assignments before retrying."
            ) from None
        except sqlite3.Error:
            raise HTTPException(503, "Queue temporarily unavailable. Refresh before retrying.") from None

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/dual-review.sqlite"))
    parser.add_argument("--reviewer", required=True, help="Configured reviewer or adjudicator identity")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be 1..65535")
    try:
        app = create_app(args.db, args.reviewer)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Review session unavailable ({type(error).__name__}).\n")
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
