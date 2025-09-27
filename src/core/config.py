"""Configuration classes for TUI session management."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal, Optional


@dataclass
class TuiSessionConfig:
    """Configuration for TUI session management."""

    # Process configuration
    command: list[str] = field(default_factory=lambda: ["claude-code"])
    cwd: Optional[str] = None
    env: dict[str, str] = field(default_factory=dict)

    # Terminal configuration
    cols: int = 120
    rows: int = 32

    # Input mode configuration
    backspace_pref: Literal["auto", "del", "bs"] = "auto"
    paste_mode: Literal["raw", "bracketed", "auto"] = "raw"

    # Text encoding
    encoding: str = "utf-8"

    def __post_init__(self) -> None:
        """Validate configuration values after initialization."""
        if not self.command:
            raise ValueError("Command cannot be empty")

        if self.cols <= 0:
            raise ValueError(f"Terminal columns must be positive, got {self.cols}")

        if self.rows <= 0:
            raise ValueError(f"Terminal rows must be positive, got {self.rows}")

        if self.cwd is not None and not os.path.exists(self.cwd):
            raise ValueError(f"Working directory does not exist: {self.cwd}")

        # Validate encoding
        try:
            "test".encode(self.encoding)
        except LookupError:
            raise ValueError(f"Unknown encoding: {self.encoding}")

    def get_env(self) -> dict[str, str]:
        """Get complete environment variables for the process."""
        # Start with system environment
        full_env = dict(os.environ)
        # Merge in custom environment variables
        full_env.update(self.env)
        return full_env


@dataclass
class VoiceConfig:
    """Configuration for voice input processing."""

    # Wake word configuration
    wake_words: list[str] = field(default_factory=lambda: ["angel"])

    # Audio configuration
    sample_rate: int = 16000
    vad_threshold: float = 0.01
    silence_timeout_s: float = 1.5

    # Speech-to-text configuration
    whisper_model: str = "whisper-1"
    mock_mode: bool = field(
        default_factory=lambda: not bool(os.getenv("OPENAI_API_KEY"))
    )

    # Processing configuration
    min_speech_duration_ms: int = 500
    max_speech_duration_s: int = 30

    def __post_init__(self) -> None:
        """Validate configuration values after initialization."""
        if not self.wake_words:
            raise ValueError("At least one wake word must be specified")

        if any(not word.strip() for word in self.wake_words):
            raise ValueError("Wake words cannot be empty or whitespace")

        if self.sample_rate <= 0:
            raise ValueError(f"Sample rate must be positive, got {self.sample_rate}")

        if not (0.0 <= self.vad_threshold <= 1.0):
            raise ValueError(
                f"VAD threshold must be between 0.0 and 1.0, got {self.vad_threshold}"
            )

        if self.silence_timeout_s <= 0:
            raise ValueError(
                f"Silence timeout must be positive, got {self.silence_timeout_s}"
            )

        if self.min_speech_duration_ms < 0:
            raise ValueError(
                f"Min speech duration cannot be negative, got {self.min_speech_duration_ms}"
            )

        if self.max_speech_duration_s <= 0:
            raise ValueError(
                f"Max speech duration must be positive, got {self.max_speech_duration_s}"
            )

        if self.min_speech_duration_ms >= self.max_speech_duration_s * 1000:
            raise ValueError(
                "Min speech duration must be less than max speech duration"
            )


@dataclass
class InputModeConfig:
    """Configuration for input mode behavior."""

    # Natural typing timing
    natural_min_delay_ms: int = 3
    natural_max_delay_ms: int = 15

    # Paste mode configuration
    paste_chunk_size: int = 64 * 1024  # 64 KiB
    paste_flush_delay_ms: int = 1

    # UTF-8 handling
    encoding: str = "utf-8"

    # Backspace behavior
    backspace_probe_enabled: bool = True
    backspace_cache_duration_s: int = 300  # 5 minutes

    def __post_init__(self) -> None:
        """Validate configuration values after initialization."""
        if self.natural_min_delay_ms < 0:
            raise ValueError(
                f"Min delay cannot be negative, got {self.natural_min_delay_ms}"
            )

        if self.natural_max_delay_ms <= 0:
            raise ValueError(
                f"Max delay must be positive, got {self.natural_max_delay_ms}"
            )

        if self.natural_min_delay_ms >= self.natural_max_delay_ms:
            raise ValueError("Min delay must be less than max delay")

        if self.paste_chunk_size <= 0:
            raise ValueError(
                f"Paste chunk size must be positive, got {self.paste_chunk_size}"
            )

        if self.paste_flush_delay_ms < 0:
            raise ValueError(
                f"Paste flush delay cannot be negative, got {self.paste_flush_delay_ms}"
            )

        if self.backspace_cache_duration_s < 0:
            raise ValueError(
                f"Cache duration cannot be negative, got {self.backspace_cache_duration_s}"
            )

        # Validate encoding
        try:
            "test".encode(self.encoding)
        except LookupError:
            raise ValueError(f"Unknown encoding: {self.encoding}")
