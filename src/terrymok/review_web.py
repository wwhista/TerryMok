"""Local-only review web application; run with python -m terrymok.review_web."""
import argparse
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from terrymok.holdout import strict_json
from terrymok.review import annotate, bind_labels, database, require_single
from terrymok.review_ui import HTML
from terrymok.site_pages import install_information_pages


class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=200)
    reviewer: str = Field(min_length=1, max_length=100)


def create_app(db_path, labels):
    with database(db_path) as db, db:
        db.execute('BEGIN IMMEDIATE')
        require_single(db)
        bind_labels(db, labels)
    app = FastAPI(title='TerryMok local review')
    install_information_pages(app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])

    @app.middleware('http')
    async def local_requests(request: Request, call_next):
        with database(db_path) as db:
            try:
                require_single(db)
            except ValueError:
                return HTMLResponse('Use the dual-review application', status_code=409,
                                    headers={'Cache-Control': 'no-store'})
        if request.method not in ('GET', 'HEAD'):
            if request.headers.get('x-review-client') != 'local-ui':
                return HTMLResponse('Local review header required', status_code=403)
            origin = request.headers.get('origin')
            if origin and origin != str(request.base_url).rstrip('/'):
                return HTMLResponse('Cross-origin request rejected', status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    @app.get('/', response_class=HTMLResponse)
    def index():
        return HTML

    @app.get('/items')
    def items(completed: bool = False, after: int = 0):
        with database(db_path) as db, db:
            db.execute('BEGIN')
            try:
                require_single(db)
            except ValueError:
                raise HTTPException(409, 'Use the dual-review application') from None
            condition = 'IS NOT NULL' if completed else 'IS NULL'
            rows = db.execute(f'SELECT id,text,label,revision FROM items WHERE label {condition} AND id>? ORDER BY id LIMIT 20', (after,)).fetchall()
            counts = dict(db.execute('SELECT CASE WHEN label IS NULL THEN \'pending\' ELSE \'completed\' END, COUNT(*) FROM items GROUP BY 1').fetchall())
            return {'items': [dict(row) for row in rows], 'labels': labels, 'counts': counts}

    @app.get('/items/{item_id}/history')
    def history(item_id: int):
        with database(db_path) as db, db:
            db.execute('BEGIN')
            try:
                require_single(db)
            except ValueError:
                raise HTTPException(409, 'Use the dual-review application') from None
            return [dict(row) for row in db.execute('SELECT revision,label,reviewer,time FROM events WHERE item_id=? ORDER BY revision', (item_id,))]

    @app.post('/items/{item_id}')
    def decide(item_id: int, decision: Decision):
        try:
            with database(db_path) as db:
                return annotate(db, item_id, decision.revision, decision.label, decision.reviewer, labels)
        except ValueError:
            raise HTTPException(409, 'Invalid category or stale revision. Refresh before retrying.') from None
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('data/review.sqlite'))
    parser.add_argument('--labels', required=True, type=Path)
    parser.add_argument('--port', type=int, default=8001)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Port must be 1..65535')
    import uvicorn
    app = create_app(args.db, strict_json(args.labels.read_text(encoding='utf-8')))
    uvicorn.run(app, host='127.0.0.1', port=args.port, access_log=False)


if __name__ == '__main__':
    main()
