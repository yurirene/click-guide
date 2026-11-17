"""Agenda clicks pela linha do tempo em amostras, sem dormir entre eles."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from click_guide.constants import DEFAULT_COUNT_MAP_6_8
from click_guide.models.music import Music, click_sample_key
from click_guide.models.time_signature import (
    duracao_passo,
    duracao_pulso_principal,
    sample_index,
    tempos,
)

# Limite de segurança para uma geração que não termine por erro de cálculo.
_MAX_STEPS = 2_000_000


@dataclass(frozen=True)
class ScheduledEvent:
    start_sample: int
    sample_key: str


class MusicalTimeline:
    """Parâmetros de uma música. Os eventos são calculados sob demanda."""

    def __init__(
        self,
        music: Music,
        sample_rate: int,
        count_map_6_8: tuple[str, ...] | list[str],
        max_sample_frames: int,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.music = music
        self.step_seconds = duracao_passo(music.bpm, music.time_signature)
        self.duration_samples = int(round(float(music.duration_minutes) * 60.0 * self.sample_rate))
        self.count_origin, self.music_origin, self._count_keys = _count_layout(
            music, self.sample_rate, tuple(count_map_6_8)
        )
        self.content_end_sample = self.music_origin + self.duration_samples
        tail = max(1, int(max_sample_frames))
        self.safety_end_sample = self.content_end_sample + tail + self.sample_rate

    def iter_groups(self) -> Iterator[tuple[ScheduledEvent, ...]]:
        if self.music.count_in.intro_enabled:
            yield (ScheduledEvent(0, "intro"),)
        pattern = self.music.click_pattern
        for index, voice_key in enumerate(self._count_keys):
            start = self.count_origin + sample_index(index, self.step_seconds, self.sample_rate)
            # Contagem e click no mesmo instante (vozes distintas no mixer).
            group = [ScheduledEvent(start, click_sample_key(pattern[index % len(pattern)]))]
            if voice_key:
                group.append(ScheduledEvent(start, voice_key))
            yield tuple(group)
        limit = self.content_end_sample
        for index in range(_MAX_STEPS):
            start = self.music_origin + sample_index(index, self.step_seconds, self.sample_rate)
            if start >= limit:
                return
            yield (ScheduledEvent(start, click_sample_key(pattern[index % len(pattern)])),)
        return


class OneshotTimeline:
    """Um único sample, usado para testar arquivo ou saída."""

    def __init__(self, frames: int, sample_rate: int, sample_key: str = "oneshot") -> None:
        self.sample_rate = int(sample_rate)
        self.music_origin = 0
        self.duration_samples = max(1, int(frames))
        self.content_end_sample = self.duration_samples
        self.safety_end_sample = self.duration_samples + self.sample_rate
        self._key = sample_key

    def iter_groups(self) -> Iterator[tuple[ScheduledEvent, ...]]:
        yield (ScheduledEvent(0, self._key),)


def build_timeline(
    music: Music,
    sample_rate: int,
    count_map_6_8: tuple[str, ...] | list[str] | None = None,
    max_sample_frames: int = 1,
) -> MusicalTimeline:
    mapping = tuple(count_map_6_8 or DEFAULT_COUNT_MAP_6_8)
    return MusicalTimeline(music, sample_rate, mapping, max_sample_frames)


def _count_layout(
    music: Music, sample_rate: int, count_map_6_8: tuple[str, ...]
) -> tuple[int, int, tuple[str, ...]]:
    pulse = duracao_pulso_principal(music.bpm)
    intro_samples = int(round(pulse * sample_rate)) if music.count_in.intro_enabled else 0
    if not music.count_in.enabled:
        return intro_samples, intro_samples, ()
    total = tempos(music.time_signature)
    if len(count_map_6_8) != 6:
        count_map_6_8 = DEFAULT_COUNT_MAP_6_8
    if music.time_signature == "6/8":
        voices = tuple(f"count_{count_map_6_8[index]}" for index in range(total))
    else:
        voices = tuple(f"count_{index}" for index in range(1, total + 1))
    step = duracao_passo(music.bpm, music.time_signature)
    music_origin = intro_samples + sample_index(total, step, sample_rate)
    return intro_samples, music_origin, voices
