"""Compassos suportados e a relação entre BPM e duração.

Em 3/4, 4/4 e 6/8 o BPM é a quantidade de semínimas por minuto. Cada posição
do editor (click) dura uma semínima. O que muda entre os compassos é só a
quantidade de posições: 3, 4 ou 6.
"""

from __future__ import annotations

COMPASSOS = {
    "3/4": {
        "tempos": 3,
        "denominador": 4,
        "passos_por_pulso": 1,
    },
    "4/4": {
        "tempos": 4,
        "denominador": 4,
        "passos_por_pulso": 1,
    },
    "6/8": {
        "tempos": 6,
        "denominador": 8,
        "passos_por_pulso": 1,
    },
}

PADRAO_INICIAL = {
    "3/4": ("audio_1", "audio_2", "audio_2"),
    "4/4": ("audio_1", "audio_2", "audio_2", "audio_2"),
    "6/8": ("audio_1", "audio_2", "audio_2", "audio_1", "audio_2", "audio_2"),
}


def compassos_disponiveis() -> tuple[str, ...]:
    return tuple(COMPASSOS)


def tempos(signature: str) -> int:
    return int(COMPASSOS[signature]["tempos"])


def descricao_bpm(signature: str) -> str:
    return "BPM (semínimas por minuto)"


def duracao_pulso_principal(bpm: float) -> float:
    """Duração de uma semínima, em segundos."""
    return 60.0 / float(bpm)


def duracao_passo(bpm: float, signature: str) -> float:
    """Duração de uma posição configurável do compasso, em segundos."""
    info = COMPASSOS[signature]
    return duracao_pulso_principal(bpm) / int(info["passos_por_pulso"])


def duracao_compasso(bpm: float, signature: str) -> float:
    return duracao_passo(bpm, signature) * tempos(signature)


def sample_index(index: int, step_seconds: float, sample_rate: int) -> int:
    """Posição absoluta em amostras.

    O arredondamento é feito sobre o índice absoluto, não somando o tamanho
    de um passo ao anterior. O erro de cada evento fica em no máximo meia
    amostra e não se acumula de compasso em compasso.
    """
    return int(round(index * step_seconds * sample_rate))
