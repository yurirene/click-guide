"""Buffer circular de tamanho fixo.

Um produtor escreve e o callback só lê. Os dois se encontram numa trava
curta, só durante a cópia de um bloco — nunca durante a mixagem, o disco
ou a interface.
"""

from __future__ import annotations

import threading

import numpy as np


class SampleRing:
    def __init__(self, capacity_frames: int, channels: int = 2) -> None:
        if capacity_frames < 2:
            raise ValueError("O buffer precisa ter ao menos 2 amostras.")
        self.capacity = int(capacity_frames)
        self.channels = int(channels)
        self.data = np.zeros((self.capacity, self.channels), dtype=np.float32)
        self.write_pos = 0
        self.read_pos = 0
        self.lock = threading.Lock()
        self.space = threading.Condition(self.lock)

    def available_unlocked(self) -> int:
        return self.write_pos - self.read_pos

    def free_unlocked(self) -> int:
        return self.capacity - (self.write_pos - self.read_pos)

    def reset_unlocked(self) -> None:
        self.write_pos = 0
        self.read_pos = 0
        self.data.fill(0)
        self.space.notify_all()

    def discard_unlocked(self) -> None:
        self.read_pos = self.write_pos
        self.data.fill(0)
        self.space.notify_all()

    def blit_unlocked(self, block: np.ndarray) -> None:
        count = int(block.shape[0])
        if count > self.free_unlocked():
            raise RuntimeError("Tentativa de escrever além da capacidade do buffer.")
        index = self.write_pos % self.capacity
        first = min(count, self.capacity - index)
        np.copyto(self.data[index:index + first], block[:first])
        rest = count - first
        if rest:
            np.copyto(self.data[:rest], block[first:])
        self.write_pos += count

    def read_into_unlocked(self, out: np.ndarray) -> None:
        count = int(out.shape[0])
        if self.available_unlocked() < count:
            raise RuntimeError("Leitura sem amostras suficientes.")
        index = self.read_pos % self.capacity
        first = min(count, self.capacity - index)
        np.copyto(out[:first], self.data[index:index + first])
        rest = count - first
        if rest:
            np.copyto(out[first:], self.data[:rest])
        self.read_pos += count
        self.space.notify()
