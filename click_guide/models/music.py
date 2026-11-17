"""Configuração versionada de uma música.

A duração informada é só o trecho musical. A contagem inicial acontece antes
e não entra nessa duração. O último click é incluído quando o início dele é
estritamente anterior ao fim da duração: se o tempo acabar exatamente em
cima de uma posição, essa posição não toca; se acabar no meio do compasso,
o compasso não é completado.
"""

from __future__ import annotations

from dataclasses import dataclass

from click_guide.constants import MAX_BPM, MAX_SONG_MINUTES, MIN_BPM
from click_guide.errors import MusicConfigError
from click_guide.models.time_signature import (
    COMPASSOS,
    PADRAO_INICIAL,
    duracao_passo,
    tempos,
)

CLICK_IDS = ("audio_1", "audio_2")
# IDs do padrão (editor/JSON) → chaves das amostras carregadas nas configurações.
CLICK_SAMPLE_KEYS = {"audio_1": "click_1", "audio_2": "click_2"}
_LEGACY_CLICKS = {"1": "audio_1", "2": "audio_2", "audio_1": "audio_1", "audio_2": "audio_2"}


def click_sample_key(pattern_id: str) -> str:
    """Converte Áudio 1/2 do padrão na chave real da amostra (click_1/click_2)."""
    try:
        return CLICK_SAMPLE_KEYS[pattern_id]
    except KeyError as exc:
        raise MusicConfigError(f"Click desconhecido no padrão: {pattern_id}.") from exc


@dataclass(frozen=True)
class CountIn:
    enabled: bool = True
    intro_enabled: bool = True

    def to_dict(self) -> dict:
        return {"enabled": self.enabled, "intro_enabled": self.intro_enabled}


@dataclass(frozen=True)
class Music:
    name: str
    bpm: float
    time_signature: str
    duration_minutes: float
    click_pattern: tuple[str, ...]
    count_in: CountIn
    version: int = 2

    def to_dict(self) -> dict:
        return {
            "version": 2,
            "name": self.name,
            "bpm": _json_number(self.bpm),
            "time_signature": self.time_signature,
            "duration_minutes": _json_number(self.duration_minutes),
            "click_pattern": list(self.click_pattern),
            "count_in": self.count_in.to_dict(),
        }


@dataclass(frozen=True)
class ParsedMusic:
    music: Music
    legacy_audio: dict[str, str]


def default_music() -> Music:
    signature = "4/4"
    return Music(
        name="Nova música",
        bpm=120,
        time_signature=signature,
        duration_minutes=5,
        click_pattern=PADRAO_INICIAL[signature],
        count_in=CountIn(enabled=True, intro_enabled=True),
    )


def pattern_for(signature: str, current: tuple[str, ...] | list[str] | None = None) -> tuple[str, ...]:
    base = PADRAO_INICIAL[signature]
    if not current:
        return base
    values = [_normalize_click(item) for item in current]
    merged = list(base)
    for index, value in enumerate(values[: len(merged)]):
        merged[index] = value
    return tuple(merged)


def required_sample_keys(music: Music, count_map_6_8: tuple[str, ...] | list[str]) -> list[str]:
    keys = ["click_1", "click_2"]
    if music.count_in.intro_enabled:
        keys.append("intro")
    if music.count_in.enabled:
        if music.time_signature == "6/8":
            keys.extend(f"count_{token}" for token in count_map_6_8)
        else:
            keys.extend(f"count_{index}" for index in range(1, tempos(music.time_signature) + 1))
    unique: list[str] = []
    for key in keys:
        if key not in unique:
            unique.append(key)
    return unique


def count_labels(music: Music, count_map_6_8: tuple[str, ...] | list[str]) -> list[str]:
    """Descrição da contagem que o operador verá no editor."""
    labels: list[str] = []
    if music.count_in.intro_enabled:
        labels.append("Intro (um tempo, sem click)")
    if not music.count_in.enabled:
        if not labels:
            labels.append("Sem contagem inicial")
        return labels
    total = tempos(music.time_signature)
    if music.time_signature == "6/8":
        mapping = list(count_map_6_8)
        for index in range(total):
            token = mapping[index] if index < len(mapping) else "?"
            labels.append(f"{index + 1} → arquivo {token}")
    else:
        labels.append("Contagem " + ", ".join(str(index) for index in range(1, total + 1)))
    return labels


def parse_music_document(data: object) -> ParsedMusic:
    if not isinstance(data, dict):
        raise MusicConfigError("O arquivo da música precisa ser um objeto JSON.")
    version = data.get("version")
    if version == 2 or _looks_like_v2(data, version):
        return ParsedMusic(_parse_v2(data), {})
    if version not in (None, 1):
        raise MusicConfigError(f"Versão de música não suportada: {version}.")
    return _migrate_legacy(data)


def _looks_like_v2(data: dict, version: object) -> bool:
    return version is None and "time_signature" in data and "duration_minutes" in data


def _parse_v2(data: dict) -> Music:
    signature = str(data.get("time_signature", "")).strip()
    if signature not in COMPASSOS:
        raise MusicConfigError("Compasso inválido. Use 3/4, 4/4 ou 6/8.")
    bpm = _number(data.get("bpm"), "BPM")
    duration = _number(data.get("duration_minutes"), "Duração")
    _validate_ranges(bpm, duration)
    pattern = _pattern(data.get("click_pattern"), signature)
    count_raw = data.get("count_in", {})
    if not isinstance(count_raw, dict):
        raise MusicConfigError("A contagem inicial está em formato inválido.")
    name = _name(data.get("name"))
    return Music(
        name=name,
        bpm=bpm,
        time_signature=signature,
        duration_minutes=duration,
        click_pattern=pattern,
        count_in=CountIn(
            enabled=bool(count_raw.get("enabled", True)),
            intro_enabled=bool(count_raw.get("intro_enabled", False)),
        ),
    )


def _migrate_legacy(data: dict) -> ParsedMusic:
    """Converte o JSON do protótipo (compassos e caminhos de áudio por música)."""
    try:
        numerator = int(data["numerator"])
        denominator = int(data["denominator"])
        bars = int(data["bars"])
        bpm = float(data["bpm"])
    except (KeyError, TypeError, ValueError) as exc:
        raise MusicConfigError("Não foi possível migrar a configuração antiga da música.") from exc
    signature = f"{numerator}/{denominator}"
    if signature not in COMPASSOS:
        raise MusicConfigError(
            f"O compasso {signature} do arquivo antigo não é suportado. Use 3/4, 4/4 ou 6/8."
        )
    if bars < 1:
        raise MusicConfigError("A configuração antiga não tem compassos válidos.")
    _validate_ranges(bpm, 0.01)
    # O protótipo só aceitava denominador 4 e media a música em compassos.
    beat_seconds = 60.0 / bpm * (4.0 / denominator)
    duration_minutes = bars * numerator * beat_seconds / 60.0
    if duration_minutes > MAX_SONG_MINUTES:
        raise MusicConfigError("A música migrada excede a duração máxima de 180 minutos.")
    pattern = _pattern(data.get("click_pattern"), signature)
    legacy = _legacy_audio(data)
    music = Music(
        name=_name(data.get("name")),
        bpm=bpm,
        time_signature=signature,
        duration_minutes=duration_minutes,
        click_pattern=pattern,
        count_in=CountIn(
            enabled=True,
            intro_enabled=bool(data.get("include_intro", False)),
        ),
    )
    return ParsedMusic(music, legacy)


def _legacy_audio(data: dict) -> dict[str, str]:
    files: dict[str, str] = {}
    clicks = data.get("click_files") or {}
    voices = data.get("voice_files") or {}
    if isinstance(clicks, dict):
        if clicks.get("1"):
            files["click_1"] = str(clicks["1"])
        if clicks.get("2"):
            files["click_2"] = str(clicks["2"])
    if isinstance(voices, dict):
        if voices.get("intro"):
            files["intro"] = str(voices["intro"])
        for token in ("1", "2", "3", "4"):
            if voices.get(token):
                files[f"count_{token}"] = str(voices[token])
    return files


def _pattern(value: object, signature: str) -> tuple[str, ...]:
    expected = tempos(signature)
    if not isinstance(value, list) or len(value) != expected:
        raise MusicConfigError(
            f"O padrão de clicks precisa ter {expected} posições para o compasso {signature}."
        )
    return tuple(_normalize_click(item) for item in value)


def _normalize_click(value: object) -> str:
    text = str(value).strip()
    try:
        return _LEGACY_CLICKS[text]
    except KeyError as exc:
        raise MusicConfigError("Cada click precisa ser Áudio 1 ou Áudio 2.") from exc


def _name(value: object) -> str:
    name = str(value or "").strip()
    if not name:
        raise MusicConfigError("Informe o nome da música.")
    if len(name) > 200:
        raise MusicConfigError("O nome da música pode ter no máximo 200 caracteres.")
    return name


def _number(value: object, label: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise MusicConfigError(f"{label} inválido.") from exc


def _validate_ranges(bpm: float, duration_minutes: float) -> None:
    if not MIN_BPM <= bpm <= MAX_BPM:
        raise MusicConfigError(f"O BPM deve estar entre {MIN_BPM} e {MAX_BPM}.")
    if not 0 < duration_minutes <= MAX_SONG_MINUTES:
        raise MusicConfigError(f"A duração deve ser maior que zero e de até {MAX_SONG_MINUTES} minutos.")


def _json_number(value: float) -> int | float:
    number = float(value)
    if number.is_integer():
        return int(number)
    return number


def bars_equivalent(music: Music) -> float:
    bar_seconds = duracao_passo(music.bpm, music.time_signature) * tempos(music.time_signature)
    if bar_seconds <= 0:
        return 0.0
    return (music.duration_minutes * 60.0) / bar_seconds
