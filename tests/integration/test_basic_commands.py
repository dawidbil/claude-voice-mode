"""Integration tests for basic command execution and keystroke injection."""

import os
import time

import pytest

from src.core.config import TuiSessionConfig, InputModeConfig
from src.core.session import TuiSession
from src.core.input_modes import InputModeController


class TestBasicCommandExecution:
    """Test basic command execution and process control."""

    def test_echo_command(self):
        """Test executing simple echo command."""
        config = TuiSessionConfig(
            command=["python", "-c", "print('Hello, World!'); input()"],
            cols=80,
            rows=24,
        )
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Give the process time to start and print
            time.sleep(0.5)

            # Read the output
            output = session.read_output(timeout=1.0)
            assert "Hello, World!" in output

            # Send enter to complete input()
            session.send_key("enter")

            # Process should exit after input()
            time.sleep(0.5)

        finally:
            session.stop()

    def test_interactive_python(self):
        """Test interactive Python session."""
        config = TuiSessionConfig(
            command=["python", "-i", "-c", "x = 42"],
            cols=80,
            rows=24,
        )
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Wait for Python to start
            time.sleep(1.0)

            # Send a command
            session.send_text("print(x)\n")

            # Read response
            time.sleep(0.5)
            output = session.read_output(timeout=2.0)
            assert "42" in output

            # Send exit command
            session.send_text("exit()\n")
            time.sleep(0.5)

        finally:
            session.stop()

    def test_batch_script_execution(self):
        """Test executing a batch script with multiple commands."""
        if os.name == "nt":
            # Windows batch
            script_content = "@echo off\necho Line 1\necho Line 2\necho Line 3\npause"
            script_ext = ".bat"
        else:
            # Unix shell script
            script_content = "#!/bin/bash\necho Line 1\necho Line 2\necho Line 3\nread"
            script_ext = ".sh"

        # Create temporary script
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix=script_ext, delete=False) as f:
            f.write(script_content)
            script_path = f.name

        # Make executable on Unix
        if os.name != "nt":
            os.chmod(script_path, 0o755)

        try:
            if os.name == "nt":
                config = TuiSessionConfig(command=[script_path])
            else:
                config = TuiSessionConfig(command=["bash", script_path])

            session = TuiSession(config)

            try:
                session.start()
                assert session.is_alive()

                # Wait for script output
                time.sleep(1.0)

                # Read output
                output = session.read_output(timeout=2.0)
                assert "Line 1" in output
                assert "Line 2" in output
                assert "Line 3" in output

                # Send enter to continue past pause/read
                session.send_key("enter")
                time.sleep(0.5)

            finally:
                session.stop()

        finally:
            # Clean up temporary file
            os.unlink(script_path)


class TestKeystrokeInjection:
    """Test keystroke injection with various key combinations."""

    def test_basic_key_injection(self):
        """Test basic key injection with cat command."""
        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        config = TuiSessionConfig(command=["cat"])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Test various keys
            test_keys = ["h", "e", "l", "l", "o", "space", "w", "o", "r", "l", "d"]
            for key in test_keys:
                session.send_key(key)
                time.sleep(0.01)  # Small delay between keys

            session.send_key("enter")

            # Read echo back
            time.sleep(0.2)
            output = session.read_output(timeout=1.0)
            assert "hello world" in output

        finally:
            session.stop()

    def test_special_key_injection(self):
        """Test special key combinations."""
        config = TuiSessionConfig(
            command=["python", "-c", """
import sys
try:
    while True:
        char = sys.stdin.read(1)
        if not char:
            break
        print(f'Got: {repr(char)}', flush=True)
except:
    pass
"""])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Wait for Python to start
            time.sleep(0.5)

            # Test special keys
            session.send_key("tab")
            time.sleep(0.1)

            session.send_key("esc")
            time.sleep(0.1)

            # Send Ctrl+C to exit
            session.send_key("ctrl+c")
            time.sleep(0.5)

        finally:
            session.stop()

    def test_arrow_key_injection(self):
        """Test arrow key injection."""
        config = TuiSessionConfig(
            command=["python", "-c", """
import sys, termios, tty
try:
    tty.setraw(sys.stdin)
    while True:
        char = sys.stdin.read(1)
        if ord(char) == 3:  # Ctrl+C
            break
        print(f'\\rGot: {repr(char)}     ', end='', flush=True)
except:
    pass
finally:
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, termios.tcgetattr(sys.stdin))
"""])

        if os.name == "nt":
            pytest.skip("Terminal raw mode test not reliable on Windows")

        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Wait for Python to start
            time.sleep(0.5)

            # Test arrow keys
            session.send_key("left")
            time.sleep(0.1)
            session.send_key("right")
            time.sleep(0.1)
            session.send_key("up")
            time.sleep(0.1)
            session.send_key("down")
            time.sleep(0.1)

            # Exit with Ctrl+C
            session.send_key("ctrl+c")
            time.sleep(0.5)

        finally:
            session.stop()


class TestInputModeController:
    """Test input mode controller with natural typing and paste modes."""

    def test_natural_typing_mode(self):
        """Test natural typing with delays."""
        config = TuiSessionConfig(command=["cat"])
        input_config = InputModeConfig(
            natural_min_delay_ms=1,  # Faster for testing
            natural_max_delay_ms=3,
        )

        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Test natural typing
            start_time = time.time()
            input_controller.send_text_natural("hello")
            end_time = time.time()

            # Should take at least min_delay * character_count
            min_expected_time = (5 * input_config.natural_min_delay_ms) / 1000.0
            assert (end_time - start_time) >= min_expected_time

            session.send_key("enter")

            # Read echo
            time.sleep(0.2)
            output = session.read_output(timeout=1.0)
            assert "hello" in output

        finally:
            session.stop()

    def test_paste_mode_small_text(self):
        """Test paste mode with small text."""
        config = TuiSessionConfig(command=["cat"], paste_mode="raw")
        input_config = InputModeConfig()

        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Test paste mode
            test_text = "This is a paste test"
            input_controller.send_text_paste(test_text)
            session.send_key("enter")

            # Read echo
            time.sleep(0.2)
            output = session.read_output(timeout=1.0)
            assert test_text in output

        finally:
            session.stop()

    def test_paste_mode_large_text(self):
        """Test paste mode with large text that requires chunking."""
        config = TuiSessionConfig(command=["cat"], paste_mode="raw")
        input_config = InputModeConfig(
            paste_chunk_size=100,  # Small chunks for testing
            paste_flush_delay_ms=10,
        )

        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Create large text that will require chunking
            large_text = "A" * 300  # 300 characters, will need 3 chunks
            input_controller.send_text_paste(large_text)
            session.send_key("enter")

            # Read echo
            time.sleep(0.5)
            output = session.read_output(timeout=2.0)
            assert "A" * 300 in output

        finally:
            session.stop()

    def test_bracketed_paste_mode(self):
        """Test bracketed paste mode."""
        config = TuiSessionConfig(command=["cat"], paste_mode="bracketed")
        input_config = InputModeConfig()

        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Test bracketed paste
            test_text = "Bracketed paste test"
            input_controller.send_text_paste(test_text)
            session.send_key("enter")

            # Read echo (will include bracket sequences)
            time.sleep(0.2)
            output = session.read_output(timeout=1.0)
            # The text should be in the output, possibly with bracket sequences
            assert test_text in output or test_text.replace(" ", "") in output.replace(" ", "")

        finally:
            session.stop()

    def test_command_natural_typing(self):
        """Test natural command typing with enter."""
        config = TuiSessionConfig(command=["python", "-i"])
        input_config = InputModeConfig(
            natural_min_delay_ms=1,
            natural_max_delay_ms=2,
        )

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Wait for Python prompt
            time.sleep(1.0)

            # Send natural command
            input_controller.send_command_natural("print('natural typing test')")

            # Read response
            time.sleep(0.5)
            output = session.read_output(timeout=2.0)
            assert "natural typing test" in output

            # Exit Python
            session.send_text("exit()\n")
            time.sleep(0.5)

        finally:
            session.stop()

    def test_utf8_safe_chunking(self):
        """Test that UTF-8 characters are not split across chunks."""
        config = TuiSessionConfig(command=["cat"], paste_mode="raw")
        input_config = InputModeConfig(
            paste_chunk_size=10,  # Very small chunks to force splitting
        )

        if os.name == "nt":
            pytest.skip("Cat command not available on Windows")

        session = TuiSession(config)
        input_controller = InputModeController(input_config, session)

        try:
            session.start()
            assert session.is_alive()

            # Test with UTF-8 characters (each emoji is multiple bytes)
            utf8_text = "Hello 🌍🚀✨ World!"
            input_controller.send_text_paste(utf8_text)
            session.send_key("enter")

            # Read echo
            time.sleep(0.3)
            output = session.read_output(timeout=2.0)
            assert utf8_text in output

        finally:
            session.stop()


class TestProcessLifecycle:
    """Test process lifecycle management."""

    def test_graceful_shutdown(self):
        """Test graceful process shutdown."""
        config = TuiSessionConfig(
            command=["python", "-c", "import time; time.sleep(10)"]
        )
        session = TuiSession(config)

        session.start()
        assert session.is_alive()

        # Test graceful stop
        start_time = time.time()
        session.stop(timeout=2.0)
        stop_time = time.time()

        assert not session.is_alive()
        # Should stop quickly since Python should respond to SIGTERM/Ctrl+C
        assert (stop_time - start_time) < 5.0

    def test_force_kill_timeout(self):
        """Test force kill when graceful shutdown times out."""
        # Create a process that ignores signals (as much as possible)
        config = TuiSessionConfig(
            command=["python", "-c", """
import signal
import time

# Ignore SIGTERM (Unix) - Windows will still respond to Ctrl+C
try:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
except AttributeError:
    pass  # Windows doesn't have SIGTERM

time.sleep(30)  # Long sleep to test timeout
"""]
        )
        session = TuiSession(config)

        session.start()
        assert session.is_alive()

        # Test forced stop with short timeout
        start_time = time.time()
        session.stop(timeout=0.5)  # Very short timeout
        stop_time = time.time()

        assert not session.is_alive()
        # Should complete within reasonable time due to force kill
        assert (stop_time - start_time) < 3.0

    def test_multiple_start_stop_cycles(self):
        """Test multiple start/stop cycles."""
        config = TuiSessionConfig(
            command=["python", "-c", "print('cycle'); input()"]
        )
        session = TuiSession(config)

        for i in range(3):
            session.start()
            assert session.is_alive()

            # Send enter to complete input()
            time.sleep(0.2)
            session.send_key("enter")
            time.sleep(0.2)

            session.stop()
            assert not session.is_alive()

    def test_resize_during_execution(self):
        """Test resizing terminal during process execution."""
        config = TuiSessionConfig(
            command=["python", "-c", "import time; time.sleep(5)"],
            cols=80,
            rows=24,
        )
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Test multiple resizes
            session.resize(100, 30)
            assert session.config.cols == 100
            assert session.config.rows == 30

            session.resize(120, 40)
            assert session.config.cols == 120
            assert session.config.rows == 40

            time.sleep(1.0)  # Let it run a bit
            assert session.is_alive()

        finally:
            session.stop()