import sqlite3
from contextlib import closing, contextmanager

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

from finlysai.config import CHECKPOINT_PATH
from finlysai.workflows.graph import build_graph


@contextmanager
def open_graph(path=CHECKPOINT_PATH):
    with closing(
        sqlite3.connect(
            str(path),
            check_same_thread=False,
        )
    ) as connection:
        serializer = JsonPlusSerializer(allowed_msgpack_modules=[])

        checkpointer = SqliteSaver(
            connection,
            serde=serializer,
        )

        yield build_graph(checkpointer)
