"""SQLModel engine + session factory."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlmodel import Session, SQLModel, create_engine

from kitchen_ops import config

_engine = create_engine(f"sqlite:///{config.DB_PATH}", echo=False)


def get_engine():
    return _engine


def create_all() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(_engine)


@contextmanager
def session() -> Iterator[Session]:
    with Session(_engine) as s:
        yield s
