import logging
import threading

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text

from app.auth import require_api_key
from app.database import engine
from app.ingestion import sync_corpus

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_api_key)])

REINDEX_LOCK_ID = 727001

@router.post("/admin/reindex", status_code=status.HTTP_202_ACCEPTED)
def reindex():
    conn = engine.connect()
    got_lock = conn.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": REINDEX_LOCK_ID}).scalar()
    if not got_lock:
        conn.close()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="re-index already running")

    def run():
        try:
            stats = sync_corpus()
            print(f"reindex finished: {stats}")
        except Exception:
            logger.exception("reindex failed")
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": REINDEX_LOCK_ID})
            conn.close()

    threading.Thread(target=run, daemon=True).start()
    return {"status": "started"}