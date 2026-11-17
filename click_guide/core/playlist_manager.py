"""Playlist em memória. Não altera o JSON das músicas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from click_guide.errors import MusicConfigError
from click_guide.models.music import Music
from click_guide.models.setlist import Playlist
from click_guide.paths import app_root, to_storage_path
from click_guide.storage.repositories import load_music, load_playlist


@dataclass
class PlaylistEntry:
    stored_path: str
    resolved_path: Path
    music: Music | None
    error: str | None


class PlaylistManager:
    def __init__(self) -> None:
        self.name = "Playlist"
        self.path: Path | None = None
        self.entries: list[PlaylistEntry] = []
        self.index = -1

    def current(self) -> Music | None:
        if not 0 <= self.index < len(self.entries):
            return None
        return self.entries[self.index].music

    def select(self, index: int) -> None:
        if not self.entries:
            self.index = -1
            return
        self.index = max(0, min(index, len(self.entries) - 1))

    def add_files(self, paths: list[str]) -> list[str]:
        notes: list[str] = []
        for raw in paths:
            entry = self._load_entry(raw, None)
            self.entries.append(entry)
            if entry.error:
                notes.append(f"{entry.stored_path}: {entry.error}")
        if self.index < 0 and self.entries:
            self.index = 0
        return notes

    def remove(self, indices: list[int]) -> None:
        for index in sorted(set(indices), reverse=True):
            if not 0 <= index < len(self.entries):
                continue
            del self.entries[index]
            if self.index > index:
                self.index -= 1
            elif self.index == index:
                self.index = min(index, len(self.entries) - 1)
        if not self.entries:
            self.index = -1

    def move(self, index: int, delta: int) -> None:
        target = index + delta
        if not 0 <= index < len(self.entries) or not 0 <= target < len(self.entries):
            return
        self.entries[index], self.entries[target] = self.entries[target], self.entries[index]
        if self.index == index:
            self.index = target
        elif self.index == target:
            self.index = index

    def load_file(self, path: str | Path) -> list[str]:
        source = Path(path)
        playlist = load_playlist(source)
        notes: list[str] = []
        entries = []
        for stored in playlist.songs:
            entry = self._load_entry(stored, source)
            entries.append(entry)
            if entry.error:
                notes.append(f"{entry.stored_path}: {entry.error}")
        self.name = playlist.name
        self.path = source
        self.entries = entries
        self.index = 0 if entries else -1
        return notes

    def to_playlist(self) -> Playlist:
        return Playlist(self.name, [entry.stored_path for entry in self.entries])

    def _load_entry(self, stored: str, playlist_path: Path | None) -> PlaylistEntry:
        resolved = _resolve_song(stored, playlist_path)
        portable = to_storage_path(resolved) if resolved.exists() else stored.replace("\\", "/")
        if not resolved.is_file():
            return PlaylistEntry(portable, resolved, None, "arquivo não encontrado")
        try:
            parsed = load_music(resolved)
        except MusicConfigError as exc:
            return PlaylistEntry(portable, resolved, None, str(exc))
        return PlaylistEntry(to_storage_path(resolved), resolved, parsed.music, None)


def _resolve_song(stored: str, playlist_path: Path | None) -> Path:
    raw = Path(stored)
    if raw.is_absolute():
        return raw
    candidates = [app_root() / raw]
    if playlist_path is not None:
        candidates.append(playlist_path.parent / raw)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]
