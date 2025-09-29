"""Input mode controllers for natural typing and paste behaviors."""

from __future__ import annotations

import asyncio
import random
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import InputModeConfig
    from .session import TuiSession


class InputModeController:
    """Controls input timing and modes for natural typing simulation."""

    def __init__(self, config: InputModeConfig, session: TuiSession) -> None:
        """Initialize input mode controller.

        Args:
            config: Input mode configuration.
            session: TUI session to control.
        """
        self.config: InputModeConfig = config
        self.session: TuiSession = session

    def _get_natural_delay(self) -> float:
        """Get random delay for natural typing simulation.

        Returns:
            Delay in seconds between keystrokes.
        """
        min_delay = self.config.natural_min_delay_ms / 1000.0
        max_delay = self.config.natural_max_delay_ms / 1000.0
        return random.uniform(min_delay, max_delay)

    def _split_utf8_safe(self, text: str, chunk_size: int) -> list[str]:
        """Split text into chunks without breaking UTF-8 characters.

        Args:
            text: Text to split.
            chunk_size: Maximum size of each chunk in bytes.

        Returns:
            List of text chunks that are UTF-8 safe.
        """
        if not text:
            return []

        chunks: list[str] = []
        current_chunk = ""
        current_bytes = 0

        for char in text:
            char_bytes = len(char.encode(self.config.encoding))

            # If adding this character would exceed chunk size, start new chunk
            if current_bytes + char_bytes > chunk_size and current_chunk:
                chunks.append(current_chunk)
                current_chunk = char
                current_bytes = char_bytes
            else:
                current_chunk += char
                current_bytes += char_bytes

        # Add the final chunk if not empty
        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def send_text_natural(self, text: str) -> None:
        """Send text with natural typing delays between characters.

        Args:
            text: Text to send with natural timing.

        Raises:
            RuntimeError: If session is not running.
        """
        if not text:
            return

        for char in text:
            self.session.send_text(char)
            # Add natural delay between characters
            delay = self._get_natural_delay()
            time.sleep(delay)

    def send_text_paste(self, text: str, use_bracketed: bool | None = None) -> None:
        """Send text in paste mode with chunking for large payloads.

        Args:
            text: Text to paste.
            use_bracketed: Whether to use bracketed paste mode.
                          If None, uses session config.

        Raises:
            RuntimeError: If session is not running.
        """
        if not text:
            return

        # For small text, just use regular paste
        text_bytes = len(text.encode(self.config.encoding))
        if text_bytes <= self.config.paste_chunk_size:
            self.session.paste(text, use_bracketed=use_bracketed)
            return

        # For large text, split into UTF-8 safe chunks
        chunks = self._split_utf8_safe(text, self.config.paste_chunk_size)

        # Determine if we should use bracketed paste
        if use_bracketed is None:
            use_bracketed = self.session.config.paste_mode == "bracketed"

        # Send chunks with small delays
        for i, chunk in enumerate(chunks):
            if use_bracketed and i == 0:
                # Start bracketed paste before first chunk
                if self.session.process:
                    _ = self.session.process.send("\x1b[200~")

            self.session.send_text(chunk)

            # Add small delay between chunks to avoid overwhelming the terminal
            if i < len(chunks) - 1:  # Don't delay after last chunk
                if self.config.paste_flush_delay_ms > 0:
                    time.sleep(self.config.paste_flush_delay_ms / 1000.0)

        if use_bracketed and chunks:
            # End bracketed paste after last chunk
            if self.session.process:
                _ = self.session.process.send("\x1b[201~")

    async def send_text_natural_async(self, text: str) -> None:
        """Send text with natural typing delays asynchronously.

        Args:
            text: Text to send with natural timing.

        Raises:
            RuntimeError: If session is not running.
        """
        if not text:
            return

        for char in text:
            self.session.send_text(char)
            # Add natural delay between characters
            delay = self._get_natural_delay()
            await asyncio.sleep(delay)

    def send_key_sequence_natural(self, keys: list[str]) -> None:
        """Send a sequence of keys with natural delays.

        Args:
            keys: List of logical key names to send.

        Raises:
            RuntimeError: If session is not running.
            ValueError: If any key is unknown.
        """
        if not keys:
            return

        for key in keys:
            self.session.send_key(key)
            # Add natural delay between keys
            delay = self._get_natural_delay()
            time.sleep(delay)

    async def send_key_sequence_natural_async(self, keys: list[str]) -> None:
        """Send a sequence of keys with natural delays asynchronously.

        Args:
            keys: List of logical key names to send.

        Raises:
            RuntimeError: If session is not running.
            ValueError: If any key is unknown.
        """
        if not keys:
            return

        for key in keys:
            self.session.send_key(key)
            # Add natural delay between keys
            delay = self._get_natural_delay()
            await asyncio.sleep(delay)

    def send_command_natural(self, command: str, press_enter: bool = True) -> None:
        """Send a command with natural typing followed by enter.

        Args:
            command: Command text to send.
            press_enter: Whether to press enter after the command.

        Raises:
            RuntimeError: If session is not running.
        """
        self.send_text_natural(command)

        if press_enter:
            # Add a slightly longer pause before pressing enter
            delay = self._get_natural_delay() * 2  # Double delay for realism
            time.sleep(delay)
            self.session.send_key("enter")

    async def send_command_natural_async(self, command: str, press_enter: bool = True) -> None:
        """Send a command with natural typing followed by enter asynchronously.

        Args:
            command: Command text to send.
            press_enter: Whether to press enter after the command.

        Raises:
            RuntimeError: If session is not running.
        """
        await self.send_text_natural_async(command)

        if press_enter:
            # Add a slightly longer pause before pressing enter
            delay = self._get_natural_delay() * 2  # Double delay for realism
            await asyncio.sleep(delay)
            self.session.send_key("enter")

    def estimate_typing_time(self, text: str) -> float:
        """Estimate how long natural typing would take.

        Args:
            text: Text to estimate timing for.

        Returns:
            Estimated time in seconds for natural typing.
        """
        if not text:
            return 0.0

        char_count = len(text)
        min_delay = self.config.natural_min_delay_ms / 1000.0
        max_delay = self.config.natural_max_delay_ms / 1000.0
        avg_delay = (min_delay + max_delay) / 2.0

        return char_count * avg_delay