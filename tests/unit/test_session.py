"""Unit tests for TuiSession class."""

import os
import time
from unittest.mock import Mock, patch

import pytest

from src.core.config import TuiSessionConfig
from src.core.session import TuiSession


class TestTuiSession:
    """Test the TuiSession class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.config = TuiSessionConfig(
            command=["echo", "test"],  # Use simple command for testing
            cols=80,
            rows=24,
        )
        self.session = TuiSession(self.config)

    def teardown_method(self):
        """Clean up after tests."""
        if self.session and self.session.is_alive():
            self.session.stop()

    def test_default_config(self):
        """Test that default configuration works."""
        session = TuiSession()
        assert session.config.command == ["claude-code"]
        assert session.config.cols == 120
        assert session.config.rows == 32
        assert not session.is_alive()

    def test_custom_config(self):
        """Test that custom configuration is used."""
        assert self.session.config.command == ["echo", "test"]
        assert self.session.config.cols == 80
        assert self.session.config.rows == 24

    def test_initial_state(self):
        """Test initial session state."""
        assert not self.session.is_alive()
        assert self.session.process is None

    def test_start_simple_command(self):
        """Test starting a simple command."""
        # Use a command that will definitely exist
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()
            assert session.process is not None
        finally:
            session.stop()

    def test_start_already_running(self):
        """Test that starting an already running session raises error."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])
        session = TuiSession(config)

        try:
            session.start()
            with pytest.raises(RuntimeError, match="already running"):
                session.start()
        finally:
            session.stop()

    def test_start_invalid_command(self):
        """Test that starting with invalid command raises error."""
        config = TuiSessionConfig(command=["nonexistent_command_12345"])
        session = TuiSession(config)

        with pytest.raises((FileNotFoundError, RuntimeError)):
            session.start()

    def test_stop_not_running(self):
        """Test that stopping a non-running session is safe."""
        self.session.stop()  # Should not raise any errors
        assert not self.session.is_alive()

    def test_stop_running_session(self):
        """Test stopping a running session."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(2)"])
        session = TuiSession(config)

        session.start()
        assert session.is_alive()

        session.stop()
        assert not session.is_alive()

    def test_resize_not_running(self):
        """Test that resizing a non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.resize(100, 50)

    def test_resize_invalid_dimensions(self):
        """Test that invalid resize dimensions raise error."""
        with pytest.raises(ValueError, match="Invalid dimensions"):
            self.session.resize(0, 50)

        with pytest.raises(ValueError, match="Invalid dimensions"):
            self.session.resize(100, -1)

    def test_resize_running_session(self):
        """Test resizing a running session."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(2)"])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Test resize
            session.resize(100, 50)
            assert session.config.cols == 100
            assert session.config.rows == 50
        finally:
            session.stop()

    def test_send_text_not_running(self):
        """Test that sending text to non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.send_text("hello")

    def test_send_key_not_running(self):
        """Test that sending key to non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.send_key("enter")

    def test_send_sequence_not_running(self):
        """Test that sending sequence to non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.send_sequence(["enter", "tab"])

    def test_paste_not_running(self):
        """Test that pasting to non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.paste("hello world")

    def test_read_output_not_running(self):
        """Test that reading output from non-running session raises error."""
        with pytest.raises(RuntimeError, match="not running"):
            self.session.read_output()

    @patch("pexpect.spawn")
    def test_send_text_running_session(self, mock_spawn):
        """Test sending text to a running session."""
        # Mock the pexpect.spawn object
        mock_process = Mock()
        mock_process.isalive.return_value = True
        mock_spawn.return_value = mock_process

        # Create session and mock start
        session = TuiSession(self.config)
        session.process = mock_process
        session._is_alive = True

        # Test send_text
        session.send_text("hello")
        mock_process.send.assert_called_once_with("hello")

    @patch("pexpect.spawn")
    def test_send_key_running_session(self, mock_spawn):
        """Test sending key to a running session."""
        # Mock the pexpect.spawn object
        mock_process = Mock()
        mock_process.isalive.return_value = True
        mock_spawn.return_value = mock_process

        # Create session and mock start
        session = TuiSession(self.config)
        session.process = mock_process
        session._is_alive = True

        # Test send_key
        session.send_key("enter")
        mock_process.send.assert_called_once_with(b"\r")

    @patch("pexpect.spawn")
    def test_paste_raw_mode(self, mock_spawn):
        """Test pasting in raw mode."""
        # Mock the pexpect.spawn object
        mock_process = Mock()
        mock_process.isalive.return_value = True
        mock_spawn.return_value = mock_process

        # Create session with raw paste mode
        config = TuiSessionConfig(paste_mode="raw")
        session = TuiSession(config)
        session.process = mock_process
        session._is_alive = True

        # Test paste
        session.paste("hello world")
        mock_process.send.assert_called_once_with("hello world")

    @patch("pexpect.spawn")
    def test_paste_bracketed_mode(self, mock_spawn):
        """Test pasting in bracketed mode."""
        # Mock the pexpect.spawn object
        mock_process = Mock()
        mock_process.isalive.return_value = True
        mock_spawn.return_value = mock_process

        # Create session with bracketed paste mode
        config = TuiSessionConfig(paste_mode="bracketed")
        session = TuiSession(config)
        session.process = mock_process
        session._is_alive = True

        # Test paste
        session.paste("hello world")

        # Should call send 3 times: start bracket, text, end bracket
        assert mock_process.send.call_count == 3
        calls = mock_process.send.call_args_list
        assert calls[0][0][0] == "\x1b[200~"  # Start bracket
        assert calls[1][0][0] == "hello world"  # Text
        assert calls[2][0][0] == "\x1b[201~"  # End bracket

    def test_context_manager(self):
        """Test using TuiSession as context manager."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])

        with TuiSession(config) as session:
            assert session.is_alive()

        # Session should be stopped after context exit
        assert not session.is_alive()

    def test_context_manager_exception(self):
        """Test context manager cleanup on exception."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])

        try:
            with TuiSession(config) as session:
                assert session.is_alive()
                raise ValueError("Test exception")
        except ValueError:
            pass

        # Session should be stopped even after exception
        assert not session.is_alive()

    def test_destructor_cleanup(self):
        """Test that destructor cleans up resources."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])
        session = TuiSession(config)
        session.start()

        # Simulate object deletion
        del session

        # No assertion here - just ensuring no exception is raised

    def test_empty_text_send(self):
        """Test that sending empty text is handled gracefully."""
        config = TuiSessionConfig(command=["python", "-c", "import time; time.sleep(1)"])
        session = TuiSession(config)

        try:
            session.start()

            # These should not raise errors
            session.send_text("")
            session.paste("")
            session.send_sequence([])
        finally:
            session.stop()


class TestTuiSessionIntegration:
    """Integration tests for TuiSession with real processes."""

    def test_cat_command_integration(self):
        """Test integration with cat command for echo testing."""
        # Skip on Windows as cat behavior differs
        if os.name == "nt":
            pytest.skip("Cat command test not reliable on Windows")

        config = TuiSessionConfig(command=["cat"])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Send text and verify it echoes back
            test_text = "hello world\n"
            session.send_text(test_text)

            # Give a moment for echo
            time.sleep(0.1)

            # Read output - should contain our text
            output = session.read_output(timeout=1.0)
            assert "hello world" in output

        finally:
            session.stop()

    def test_python_command_integration(self):
        """Test integration with Python interpreter."""
        config = TuiSessionConfig(command=["python", "-i", "-c", "print('ready')"])
        session = TuiSession(config)

        try:
            session.start()
            assert session.is_alive()

            # Give Python time to start
            time.sleep(0.5)

            # Read initial output
            output = session.read_output(timeout=2.0)
            assert "ready" in output

            # Send a simple command
            session.send_text("print('test')\n")

            # Read response
            time.sleep(0.1)
            output = session.read_output(timeout=1.0)
            assert "test" in output

        finally:
            session.stop()