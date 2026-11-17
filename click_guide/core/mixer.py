"""Mistura um bloco a partir de vozes já carregadas na memória."""

from __future__ import annotations

import numpy as np

from click_guide.constants import MAX_VOICES
from click_guide.core.audio_scheduler import ScheduledEvent


class _Voice:
    __slots__ = ("data", "start")

    def __init__(self, data: np.ndarray, start: int) -> None:
        self.data = data
        self.start = start


class BlockMixer:
    def __init__(self, blocksize: int, channels: int = 2, max_voices: int = MAX_VOICES, limiter: bool = True) -> None:
        self.blocksize = int(blocksize)
        self.block = np.zeros((self.blocksize, channels), dtype=np.float32)
        self.voices: list[_Voice] = []
        self.max_voices = int(max_voices)
        self.limiter = limiter
        self.dropped = 0

    @property
    def active_count(self) -> int:
        return len(self.voices)

    def render(
        self,
        produced: int,
        events: list[ScheduledEvent],
        samples: dict[str, np.ndarray],
    ) -> np.ndarray:
        block = self.block
        block.fill(0)
        for event in events:
            self._trigger(event, samples)
        self._mix(produced)
        if self.limiter:
            # Saturação sem estado: não cria degrau entre blocos quando há sobreposição.
            np.multiply(block, np.float32(0.85), out=block)
            np.tanh(block, out=block)
        else:
            np.clip(block, -1.0, 1.0, out=block)
        block_end = produced + self.blocksize
        self.voices = [voice for voice in self.voices if voice.start + len(voice.data) > block_end]
        return block

    def _trigger(self, event: ScheduledEvent, samples: dict[str, np.ndarray]) -> None:
        data = samples.get(event.sample_key)
        if data is None or len(data) == 0:
            return
        if len(self.voices) >= self.max_voices:
            oldest = min(range(len(self.voices)), key=lambda index: self.voices[index].start)
            self.voices.pop(oldest)
            self.dropped += 1
        self.voices.append(_Voice(data, event.start_sample))

    def _mix(self, produced: int) -> None:
        block = self.block
        frames = self.blocksize
        for voice in self.voices:
            data_pos = produced - voice.start
            offset = 0
            if data_pos < 0:
                offset = -data_pos
                data_pos = 0
            remaining = len(voice.data) - data_pos
            room = frames - offset
            if remaining <= 0 or room <= 0:
                continue
            count = remaining if remaining < room else room
            np.add(
                block[offset:offset + count],
                voice.data[data_pos:data_pos + count],
                out=block[offset:offset + count],
            )
