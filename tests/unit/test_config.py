"""Unit tests for configuration classes."""

import tempfile
import pytest
from src.core.config import TuiSessionConfig, VoiceConfig, InputModeConfig


class TestTuiSessionConfig:
    """Test the TuiSessionConfig class."""

    def test_default_config(self):
        """Test that default configuration is valid."""
        config = TuiSessionConfig()
        assert config.command == ["claude-code"]
        assert config.cwd is None
        assert config.cols == 120
        assert config.rows == 32
        assert config.encoding == "utf-8"

    def test_valid_custom_config(self):
        """Test valid custom configuration."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TuiSessionConfig(
                command=["python", "-m", "claude"],
                cwd=temp_dir,
                cols=80,
                rows=24,
                encoding="ascii",
            )
            assert config.command == ["python", "-m", "claude"]
            assert config.cwd == temp_dir

    def test_empty_command_validation(self):
        """Test that empty command raises ValueError."""
        with pytest.raises(ValueError, match="Command cannot be empty"):
            TuiSessionConfig(command=[])

    def test_invalid_columns_validation(self):
        """Test that invalid columns raise ValueError."""
        with pytest.raises(ValueError, match="Terminal columns must be positive"):
            TuiSessionConfig(cols=0)

        with pytest.raises(ValueError, match="Terminal columns must be positive"):
            TuiSessionConfig(cols=-5)

    def test_invalid_rows_validation(self):
        """Test that invalid rows raise ValueError."""
        with pytest.raises(ValueError, match="Terminal rows must be positive"):
            TuiSessionConfig(rows=0)

        with pytest.raises(ValueError, match="Terminal rows must be positive"):
            TuiSessionConfig(rows=-10)

    def test_invalid_cwd_validation(self):
        """Test that invalid working directory raises ValueError."""
        with pytest.raises(ValueError, match="Working directory does not exist"):
            TuiSessionConfig(cwd="/nonexistent/directory")

    def test_invalid_encoding_validation(self):
        """Test that invalid encoding raises ValueError."""
        with pytest.raises(ValueError, match="Unknown encoding"):
            TuiSessionConfig(encoding="invalid-encoding-name")

    def test_get_env(self):
        """Test environment variable handling."""
        config = TuiSessionConfig(env={"TEST_VAR": "test_value"})
        env = config.get_env()

        # Should include system environment
        assert "PATH" in env or "Path" in env  # Windows vs Unix

        # Should include custom environment
        assert env["TEST_VAR"] == "test_value"


class TestVoiceConfig:
    """Test the VoiceConfig class."""

    def test_default_config(self):
        """Test that default configuration is valid."""
        config = VoiceConfig()
        assert config.wake_words == ["angel"]
        assert config.sample_rate == 16000
        assert config.vad_threshold == 0.01
        assert config.silence_timeout_s == 1.5

    def test_valid_custom_config(self):
        """Test valid custom configuration."""
        config = VoiceConfig(
            wake_words=["hey", "claude"],
            sample_rate=44100,
            vad_threshold=0.05,
            silence_timeout_s=2.0,
            min_speech_duration_ms=100,
            max_speech_duration_s=60,
        )
        assert config.wake_words == ["hey", "claude"]
        assert config.sample_rate == 44100

    def test_empty_wake_words_validation(self):
        """Test that empty wake words raise ValueError."""
        with pytest.raises(
            ValueError, match="At least one wake word must be specified"
        ):
            VoiceConfig(wake_words=[])

    def test_whitespace_wake_words_validation(self):
        """Test that whitespace-only wake words raise ValueError."""
        with pytest.raises(
            ValueError, match="Wake words cannot be empty or whitespace"
        ):
            VoiceConfig(wake_words=["  ", "\t", "\n"])

    def test_invalid_sample_rate_validation(self):
        """Test that invalid sample rates raise ValueError."""
        with pytest.raises(ValueError, match="Sample rate must be positive"):
            VoiceConfig(sample_rate=0)

        with pytest.raises(ValueError, match="Sample rate must be positive"):
            VoiceConfig(sample_rate=-1000)

    def test_invalid_vad_threshold_validation(self):
        """Test that invalid VAD thresholds raise ValueError."""
        with pytest.raises(
            ValueError, match="VAD threshold must be between 0.0 and 1.0"
        ):
            VoiceConfig(vad_threshold=-0.1)

        with pytest.raises(
            ValueError, match="VAD threshold must be between 0.0 and 1.0"
        ):
            VoiceConfig(vad_threshold=1.5)

    def test_invalid_silence_timeout_validation(self):
        """Test that invalid silence timeout raises ValueError."""
        with pytest.raises(ValueError, match="Silence timeout must be positive"):
            VoiceConfig(silence_timeout_s=0)

        with pytest.raises(ValueError, match="Silence timeout must be positive"):
            VoiceConfig(silence_timeout_s=-1.5)

    def test_invalid_speech_durations_validation(self):
        """Test that invalid speech durations raise ValueError."""
        with pytest.raises(ValueError, match="Min speech duration cannot be negative"):
            VoiceConfig(min_speech_duration_ms=-100)

        with pytest.raises(ValueError, match="Max speech duration must be positive"):
            VoiceConfig(max_speech_duration_s=0)

        with pytest.raises(
            ValueError, match="Min speech duration must be less than max"
        ):
            VoiceConfig(min_speech_duration_ms=5000, max_speech_duration_s=3)


class TestInputModeConfig:
    """Test the InputModeConfig class."""

    def test_default_config(self):
        """Test that default configuration is valid."""
        config = InputModeConfig()
        assert config.natural_min_delay_ms == 3
        assert config.natural_max_delay_ms == 15
        assert config.paste_chunk_size == 64 * 1024
        assert config.encoding == "utf-8"

    def test_valid_custom_config(self):
        """Test valid custom configuration."""
        config = InputModeConfig(
            natural_min_delay_ms=1,
            natural_max_delay_ms=50,
            paste_chunk_size=32 * 1024,
            paste_flush_delay_ms=5,
            encoding="ascii",
            backspace_cache_duration_s=600,
        )
        assert config.natural_min_delay_ms == 1
        assert config.natural_max_delay_ms == 50

    def test_invalid_delay_validation(self):
        """Test that invalid delays raise ValueError."""
        with pytest.raises(ValueError, match="Min delay cannot be negative"):
            InputModeConfig(natural_min_delay_ms=-1)

        with pytest.raises(ValueError, match="Max delay must be positive"):
            InputModeConfig(natural_max_delay_ms=0)

        with pytest.raises(ValueError, match="Min delay must be less than max delay"):
            InputModeConfig(natural_min_delay_ms=20, natural_max_delay_ms=10)

    def test_invalid_paste_config_validation(self):
        """Test that invalid paste configuration raises ValueError."""
        with pytest.raises(ValueError, match="Paste chunk size must be positive"):
            InputModeConfig(paste_chunk_size=0)

        with pytest.raises(ValueError, match="Paste flush delay cannot be negative"):
            InputModeConfig(paste_flush_delay_ms=-1)

    def test_invalid_cache_duration_validation(self):
        """Test that invalid cache duration raises ValueError."""
        with pytest.raises(ValueError, match="Cache duration cannot be negative"):
            InputModeConfig(backspace_cache_duration_s=-1)

    def test_invalid_encoding_validation(self):
        """Test that invalid encoding raises ValueError."""
        with pytest.raises(ValueError, match="Unknown encoding"):
            InputModeConfig(encoding="invalid-encoding-name")

    def test_edge_case_delays(self):
        """Test edge cases for delay configuration."""
        # Min delay can be 0
        config = InputModeConfig(natural_min_delay_ms=0, natural_max_delay_ms=1)
        assert config.natural_min_delay_ms == 0

        # Equal delays should fail
        with pytest.raises(ValueError, match="Min delay must be less than max delay"):
            InputModeConfig(natural_min_delay_ms=5, natural_max_delay_ms=5)
