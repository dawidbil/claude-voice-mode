"""TUI session management with PTY/ConPTY spawning."""

from __future__ import annotations

import signal
import sys
import time
from typing import Any

import pexpect

from .config import TuiSessionConfig
from .key_mapper import KeyMapper


# Handle Windows vs POSIX pexpect differences
if sys.platform == "win32":
    from pexpect.popen_spawn import PopenSpawn
    spawn_class = PopenSpawn
else:
    spawn_class = pexpect.spawn


class TuiSession:
    """Manages a TUI process spawned under PTY/ConPTY with keystroke injection."""

    def __init__(self, config: TuiSessionConfig | None = None) -> None:
        """Initialize TUI session with configuration.

        Args:
            config: Session configuration. If None, uses default configuration.
        """
        self.config: TuiSessionConfig = config or TuiSessionConfig()
        self.process: pexpect.spawn[str] | None = None
        self.key_mapper: KeyMapper = KeyMapper()
        self._is_alive: bool = False

    def start(self) -> None:
        """Start the TUI process under PTY/ConPTY.

        Raises:
            RuntimeError: If process is already running or fails to start.
            FileNotFoundError: If command executable is not found.
            PermissionError: If insufficient permissions to execute command.
        """
        if self.is_alive():
            raise RuntimeError("TUI session is already running")

        try:
            # Build command for pexpect (handle Windows vs POSIX differences)
            if sys.platform == "win32":
                # On Windows, use command list directly with PopenSpawn
                command = self.config.command
            else:
                # On POSIX, join command into string for spawn
                command = " ".join(self.config.command)

            # Spawn the process
            if sys.platform == "win32":
                # Windows: Use PopenSpawn with list
                self.process = spawn_class(
                    command,
                    cwd=self.config.cwd,
                    encoding=self.config.encoding,
                    codec_errors="replace",
                )
            else:
                # POSIX: Use spawn with string and dimensions
                self.process = spawn_class(
                    command,
                    cwd=self.config.cwd,
                    env=None,
                    encoding=self.config.encoding,
                    codec_errors="replace",
                    dimensions=(self.config.rows, self.config.cols),
                )

            # Set a reasonable timeout for operations
            self.process.timeout = 30

            # Wait a moment for process to initialize
            time.sleep(0.1)

            # Verify process started successfully
            if not self.process.isalive():
                raise RuntimeError(f"Process failed to start: {self.config.command}")

            self._is_alive = True

        except pexpect.exceptions.ExceptionPexpect as e:
            raise RuntimeError(f"Failed to spawn process: {e}") from e
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Command not found: {self.config.command[0]}") from e
        except PermissionError as e:
            raise PermissionError(f"Permission denied executing: {self.config.command[0]}") from e

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the TUI process gracefully.

        Args:
            timeout: Maximum time to wait for graceful shutdown before force kill.
        """
        if not self.process or not self.is_alive():
            self._is_alive = False
            return

        try:
            # Try graceful shutdown first
            if sys.platform == "win32":
                # On Windows, send Ctrl+C
                self.process.sendcontrol('c')
            else:
                # On POSIX, send SIGTERM
                self.process.terminate()

            # Wait for process to exit gracefully
            start_time = time.time()
            while self.process.isalive() and (time.time() - start_time) < timeout:
                time.sleep(0.1)

            # Force kill if still alive
            if self.process.isalive():
                if sys.platform == "win32":
                    self.process.kill(signal.SIGKILL)
                else:
                    self.process.kill(signal.SIGKILL)

                # Final check
                time.sleep(0.1)
                if self.process.isalive():
                    raise RuntimeError("Failed to terminate process")

        except Exception:
            # Ensure we mark as not alive even if cleanup fails
            pass
        finally:
            self._is_alive = False
            if self.process:
                self.process.close()
                self.process = None

    def is_alive(self) -> bool:
        """Check if the TUI process is running.

        Returns:
            True if process is alive and responsive, False otherwise.
        """
        if not self._is_alive or not self.process:
            return False

        # Check if pexpect thinks the process is alive
        if not self.process.isalive():
            self._is_alive = False
            return False

        return True

    def resize(self, cols: int, rows: int) -> None:
        """Resize the terminal window.

        Args:
            cols: New number of columns.
            rows: New number of rows.

        Raises:
            RuntimeError: If session is not running or resize fails.
            ValueError: If dimensions are invalid.
        """
        if cols <= 0 or rows <= 0:
            raise ValueError(f"Invalid dimensions: {cols}x{rows}")

        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot resize: TUI session is not running")

        try:
            # Only try to resize if we're on POSIX (Windows PopenSpawn doesn't support setwinsize)
            if sys.platform != "win32" and hasattr(self.process, 'setwinsize'):
                self.process.setwinsize(rows, cols)

            # Update config to reflect new size (even if we can't actually resize on Windows)
            self.config.cols = cols
            self.config.rows = rows
        except Exception as e:
            raise RuntimeError(f"Failed to resize terminal: {e}") from e

    def send_text(self, text: str) -> None:
        """Send text to the TUI process.

        Args:
            text: Text to send. Will be encoded using session encoding.

        Raises:
            RuntimeError: If session is not running.
            UnicodeEncodeError: If text cannot be encoded.
        """
        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot send text: TUI session is not running")

        if not text:
            return

        try:
            # Send text directly to the process
            _ = self.process.send(text)
        except Exception as e:
            raise RuntimeError(f"Failed to send text: {e}") from e

    def send_key(self, key: str) -> None:
        """Send a logical key to the TUI process.

        Args:
            key: Logical key name (e.g., 'enter', 'tab', 'ctrl+c', 'alt+m').

        Raises:
            RuntimeError: If session is not running.
            ValueError: If key is unknown.
        """
        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot send key: TUI session is not running")

        try:
            key_bytes = self.key_mapper.map_key(key)
            _ = self.process.send(key_bytes)
        except Exception as e:
            raise RuntimeError(f"Failed to send key '{key}': {e}") from e

    def send_sequence(self, keys: list[str]) -> None:
        """Send a sequence of logical keys to the TUI process.

        Args:
            keys: List of logical key names to send in order.

        Raises:
            RuntimeError: If session is not running.
            ValueError: If any key is unknown.
        """
        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot send sequence: TUI session is not running")

        for key in keys:
            self.send_key(key)

    def paste(self, text: str, use_bracketed: bool | None = None) -> None:
        """Paste large text efficiently to the TUI process.

        Args:
            text: Text to paste.
            use_bracketed: Whether to use bracketed paste mode.
                          If None, uses config.paste_mode setting.

        Raises:
            RuntimeError: If session is not running.
        """
        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot paste: TUI session is not running")

        if not text:
            return

        # Determine paste mode
        if use_bracketed is None:
            use_bracketed = self.config.paste_mode == "bracketed"

        try:
            if use_bracketed:
                # Use bracketed paste mode (safer for large text)
                _ = self.process.send("\x1b[200~")  # Start bracketed paste
                _ = self.process.send(text)
                _ = self.process.send("\x1b[201~")  # End bracketed paste
            else:
                # Raw paste - send text directly
                self.send_text(text)

        except Exception as e:
            raise RuntimeError(f"Failed to paste text: {e}") from e

    def read_output(self, timeout: float = 1.0) -> str:
        """Read available output from the TUI process.

        Args:
            timeout: Maximum time to wait for output.

        Returns:
            Output text from the process, or empty string if no output.

        Raises:
            RuntimeError: If session is not running.
        """
        if not self.is_alive() or not self.process:
            raise RuntimeError("Cannot read output: TUI session is not running")

        try:
            # Set timeout and try to read
            original_timeout = self.process.timeout
            self.process.timeout = timeout

            try:
                # Read until timeout or no more data
                output = self.process.read_nonblocking(size=8192, timeout=timeout)
                return output if isinstance(output, str) else output.decode(self.config.encoding, errors="replace")
            except pexpect.TIMEOUT:
                return ""
            except pexpect.EOF:
                # Process ended
                self._is_alive = False
                return ""
            finally:
                self.process.timeout = original_timeout

        except Exception as e:
            raise RuntimeError(f"Failed to read output: {e}") from e

    def __enter__(self) -> TuiSession:
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit with cleanup."""
        self.stop()

    def __del__(self) -> None:
        """Destructor to ensure cleanup."""
        if hasattr(self, 'process') and self.process:
            try:
                self.stop()
            except Exception:
                pass  # Ignore errors during cleanup