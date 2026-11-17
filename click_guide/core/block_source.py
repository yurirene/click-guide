"""Gera blocos contínuos sem montar a música inteira."""

from __future__ import annotations

from typing import Iterator

import numpy as np

from click_guide.constants import MAX_VOICES
from click_guide.core.mixer import BlockMixer


class EventStream:
    def __init__(self, timeline) -> None:
        self._groups = iter(timeline.iter_groups())
        self._pending: tuple | None = None
        self.finished = False

    def pull_before(self, sample_end: int) -> list:
        events = []
        while True:
            if self._pending is None and not self.finished:
                try:
                    self._pending = next(self._groups)
                except StopIteration:
                    self.finished = True
                    self._pending = None
            if not self._pending:
                break
            if self._pending[0].start_sample >= sample_end:
                break
            events.extend(self._pending)
            self._pending = None
        return events


def iterate_blocks(
    timeline,
    samples: dict[str, np.ndarray],
    blocksize: int,
    should_stop,
    limiter: bool = True,
    max_voices: int = MAX_VOICES,
    drop_counter: list[int] | None = None,
) -> Iterator[tuple[np.ndarray, bool]]:
    """Entrega blocos reutilizados. O consumidor precisa copiar antes do próximo passo."""
    mixer = BlockMixer(blocksize, 2, max_voices=max_voices, limiter=limiter)
    stream = EventStream(timeline)
    produced = 0
    while not should_stop():
        if produced >= timeline.safety_end_sample:
            return
        events = stream.pull_before(produced + blocksize)
        if (
            not events
            and stream.finished
            and mixer.active_count == 0
            and produced >= timeline.content_end_sample
        ):
            return
        block = mixer.render(produced, events, samples)
        produced += blocksize
        is_last = (
            stream.finished
            and mixer.active_count == 0
            and produced >= timeline.content_end_sample
        ) or produced >= timeline.safety_end_sample
        if drop_counter is not None:
            drop_counter[:] = [mixer.dropped]
        yield block, is_last
        if is_last:
            return
