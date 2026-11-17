"""Playlist independente das músicas."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Playlist:
    name: str = "Playlist"
    songs: list[str] = field(default_factory=list)
    version: int = 1

    def to_dict(self) -> dict:
        return {"version": 1, "name": self.name, "songs": list(self.songs)}
