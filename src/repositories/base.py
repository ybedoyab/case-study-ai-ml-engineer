"""
Abstract base repository — enforces the data-access interface.
Services depend on this abstraction, not on concrete SQLite/file implementations.
Swapping the storage backend requires only a new implementation, not service changes.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    @abstractmethod
    def save(self, entity: T) -> None: ...

    @abstractmethod
    def get_by_id(self, id: str) -> T | None: ...

    @abstractmethod
    def list_all(self) -> list[T]: ...
