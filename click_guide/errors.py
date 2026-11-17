"""Erros de domínio do Click Guide."""


class ClickGuideError(Exception):
    """Erro recuperável com mensagem adequada para o operador."""


class MusicConfigError(ClickGuideError):
    """JSON de música ausente, incompatível ou inválido."""


class AudioFileError(ClickGuideError):
    """Arquivo de áudio ausente ou ilegível."""


class AudioEngineError(ClickGuideError):
    """Falha ao abrir ou comandar a saída de áudio."""


class PlayerError(ClickGuideError):
    """Comando de reprodução recusado."""


class MidiError(ClickGuideError):
    """Falha de conexão ou configuração MIDI."""


class PlaylistError(ClickGuideError):
    """Playlist ausente ou inválida."""
