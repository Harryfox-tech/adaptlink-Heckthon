from __future__ import annotations

import logging
from threading import Lock
from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.core.db import get_psycopg_conninfo

logger = logging.getLogger(__name__)

_checkpointer: Any | None = None
_pool: Any | None = None
_setup_lock = Lock()


def get_langgraph_checkpointer() -> Any:
    """
    LangGraph 官方检查点：
    - 有 DATABASE_URL → PostgresSaver（表 checkpoints / checkpoint_writes 等）
    - 无 DB → MemorySaver（单进程内存）
    """
    global _checkpointer, _pool
    with _setup_lock:
        if _checkpointer is not None:
            return _checkpointer

        conninfo = get_psycopg_conninfo()
        if conninfo:
            pool = None
            try:
                from langgraph.checkpoint.postgres import PostgresSaver
                from psycopg.rows import dict_row
                from psycopg_pool import ConnectionPool

                # PostgresSaver reads named columns and creates indexes concurrently.
                pool = ConnectionPool(
                    conninfo=conninfo,
                    kwargs={
                        "autocommit": True,
                        "row_factory": dict_row,
                        "prepare_threshold": None,
                        "connect_timeout": 5,
                    },
                    min_size=1,
                    max_size=5,
                    timeout=5,
                    check=ConnectionPool.check_connection,
                    open=True,
                )
                saver = PostgresSaver(pool)
                saver.setup()
                _pool = pool
                _checkpointer = saver
                logger.info("LangGraph checkpointer: PostgresSaver enabled")
                return saver
            except Exception:
                if pool is not None:
                    pool.close()
                logger.warning("PostgresSaver setup failed, using memory checkpoints", exc_info=True)

        _checkpointer = MemorySaver()
        return _checkpointer


def agent_run_config(thread_id: str, recursion_limit: int = 14) -> dict[str, Any]:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": recursion_limit,
    }
