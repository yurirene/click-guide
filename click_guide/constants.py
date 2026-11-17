"""Identificadores compartilhados por músicas, amostras e MIDI."""

from __future__ import annotations

FORMAT_VERSION_MUSIC = 2
FORMAT_VERSION_PLAYLIST = 1
FORMAT_VERSION_SETTINGS = 1

SAMPLE_SLOTS: tuple[tuple[str, str, bool], ...] = (
    ("click_1", "Click 1", True),
    ("click_2", "Click 2", True),
    ("intro", "Intro", True),
    ("count_1", "Contagem 1", True),
    ("count_2", "Contagem 2", True),
    ("count_3", "Contagem 3", True),
    ("count_4", "Contagem 4", True),
    ("count_5", "Contagem 5 (opcional)", False),
    ("count_6", "Contagem 6 (opcional)", False),
)

SAMPLE_KEYS = tuple(item[0] for item in SAMPLE_SLOTS)
OPTIONAL_SAMPLE_KEYS = frozenset(key for key, _label, required in SAMPLE_SLOTS if not required)
COUNT_TOKENS = ("1", "2", "3", "4", "5", "6")

# Posições 1–4 usam os arquivos homônimos. As posições 5 e 6 reutilizam 2 e 3,
# então o 6/8 não exige os arquivos opcionais 5 e 6. O mapa pode ser trocado
# nas configurações.
DEFAULT_COUNT_MAP_6_8 = ("1", "2", "3", "4", "2", "3")

MIDI_FUNCTIONS: tuple[tuple[str, str], ...] = (
    ("volume", "Volume"),
    ("play", "Play"),
    ("play_no_intro", "Play sem intro"),
    ("stop", "Stop"),
    ("previous", "Música anterior"),
    ("next", "Próxima música"),
)

MAX_VOICES = 32
MAX_SONG_MINUTES = 180
MIN_BPM = 30
MAX_BPM = 300
DEFAULT_SAMPLE_RATE = 44100
DEFAULT_BLOCKSIZE = 512
# 80 ms chegou a gerar um alerta do PortAudio nesta máquina; 120 e 150 ms não.
# 150 ms fica como margem para pausas do coletor de lixo do Python.
DEFAULT_BUFFER_MS = 150
MIN_BUFFER_MS = 40
MAX_BUFFER_MS = 1000
