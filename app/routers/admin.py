import logging
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import require_api_key
from app.ingestion import release_reindex_lock, sync_corpus, try_acquire_reindex_lock

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_api_key)])

# The run happens in a background thread, so its outcome is invisible to the caller
# that got the 202. Keep the last run's result where n8n (or a person) can read it.
# Process-local: with several workers, each has its own copy.
_last_run: dict = {"status": "never run"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@router.post("/admin/reindex", status_code=status.HTTP_202_ACCEPTED)
def reindex():
    conn = try_acquire_reindex_lock()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="re-index already running")

    _last_run.clear()
    _last_run.update(status="running", started_at=_now())

    def run():
        try:
            stats = sync_corpus()
            _last_run.update(status="ok", finished_at=_now(), stats=vars(stats))
            logger.info("reindex finished: %s", stats)
        except Exception as e:
            _last_run.update(status="failed", finished_at=_now(), error=str(e))
            logger.exception("reindex failed")
        finally:
            release_reindex_lock(conn)

    threading.Thread(target=run, daemon=True).start()
    return {"status": "started"}


@router.get("/admin/reindex")
def reindex_status():
    return _last_run
