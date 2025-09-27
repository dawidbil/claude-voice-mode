"""Unit tests for key mapping functionality."""

import pytest
import time
from src.core.key_mapper import KeyMapper


class TestKeyMapper:
    """Test the KeyMapper class."""

    def setup_method(self):
        """Set up test fixture."""
        self.mapper = KeyMapper()

    def test_basic_keys(self):
        """Test mapping of basic keys."""
        assert self.mapper.map_key("enter") == b"\r"
        assert self.mapper.map_key("tab") == b"\t"
        assert self.mapper.map_key("esc") == b"\x1b"
        assert self.mapper.map_key("space") == b" "

    def test_single_characters(self):
        """Test mapping of single characters."""
        # Letters
        assert self.mapper.map_key("a") == b"a"
        assert self.mapper.map_key("z") == b"z"
        assert self.mapper.map_key("A") == b"A"
        assert self.mapper.map_key("Z") == b"Z"

        # Numbers
        assert self.mapper.map_key("0") == b"0"
        assert self.mapper.map_key("9") == b"9"

        # Common symbols
        assert self.mapper.map_key("!") == b"!"
        assert self.mapper.map_key("@") == b"@"
        assert self.mapper.map_key("#") == b"#"
        assert self.mapper.map_key("$") == b"$"

    def test_navigation_keys(self):
        """Test mapping of navigation keys."""
        assert self.mapper.map_key("left") == b"\x1b[D"
        assert self.mapper.map_key("right") == b"\x1b[C"
        assert self.mapper.map_key("up") == b"\x1b[A"
        assert self.mapper.map_key("down") == b"\x1b[B"
        assert self.mapper.map_key("home") == b"\x1b[H"
        assert self.mapper.map_key("end") == b"\x1b[F"
        assert self.mapper.map_key("pgup") == b"\x1b[5~"
        assert self.mapper.map_key("pgdn") == b"\x1b[6~"

    def test_special_combinations(self):
        """Test special key combinations."""
        assert self.mapper.map_key("shift+tab") == b"\x1b[Z"

    def test_ctrl_letter_combinations(self):
        """Test Ctrl+letter combinations."""
        assert self.mapper.map_key("ctrl+a") == b"\x01"
        assert self.mapper.map_key("ctrl+c") == b"\x03"
        assert self.mapper.map_key("ctrl+z") == b"\x1a"

        # Test case insensitive
        assert self.mapper.map_key("CTRL+A") == b"\x01"
        assert self.mapper.map_key("Ctrl+C") == b"\x03"

    def test_alt_letter_combinations(self):
        """Test Alt+letter combinations."""
        assert self.mapper.map_key("alt+m") == b"\x1b" + b"m"
        assert self.mapper.map_key("alt+a") == b"\x1b" + b"a"
        assert self.mapper.map_key("alt+z") == b"\x1b" + b"z"

        # Test case insensitive
        assert self.mapper.map_key("ALT+M") == b"\x1b" + b"m"

    def test_modified_arrow_keys(self):
        """Test modified arrow key combinations."""
        # Ctrl+arrows
        assert self.mapper.map_key("ctrl+left") == b"\x1b[1;5D"
        assert self.mapper.map_key("ctrl+right") == b"\x1b[1;5C"
        assert self.mapper.map_key("ctrl+up") == b"\x1b[1;5A"
        assert self.mapper.map_key("ctrl+down") == b"\x1b[1;5B"

        # Shift+arrows
        assert self.mapper.map_key("shift+left") == b"\x1b[1;2D"
        assert self.mapper.map_key("shift+right") == b"\x1b[1;2C"

        # Alt+arrows
        assert self.mapper.map_key("alt+left") == b"\x1b[1;3D"
        assert self.mapper.map_key("alt+right") == b"\x1b[1;3C"

    def test_complex_modifier_combinations(self):
        """Test complex modifier combinations."""
        assert self.mapper.map_key("shift+ctrl+left") == b"\x1b[1;6D"
        assert self.mapper.map_key("alt+ctrl+right") == b"\x1b[1;7C"
        assert self.mapper.map_key("shift+alt+left") == b"\x1b[1;4D"

    def test_other_modified_keys(self):
        """Test other modified key combinations."""
        assert self.mapper.map_key("shift+home") == b"\x1b[1;2H"
        assert self.mapper.map_key("shift+end") == b"\x1b[1;2F"

    def test_backspace_default(self):
        """Test default backspace behavior."""
        # Should default to DEL (0x7F)
        assert self.mapper.map_key("backspace") == b"\x7f"

    def test_backspace_caching(self):
        """Test backspace sequence caching."""
        # Set a preference
        self.mapper.set_backspace_preference(b"\x08")
        assert self.mapper.map_key("backspace") == b"\x08"

        # Should use cached value
        assert self.mapper.map_key("backspace") == b"\x08"

    def test_backspace_cache_expiry(self):
        """Test backspace cache expiration."""
        # Set a short cache duration for testing
        self.mapper._cache_duration = 0.1
        self.mapper.set_backspace_preference(b"\x08")
        assert self.mapper.map_key("backspace") == b"\x08"

        # Wait for cache to expire
        time.sleep(0.2)

        # Should revert to default
        result = self.mapper.map_key("backspace")
        assert result == b"\x7f"  # Default

    def test_backspace_preference_validation(self):
        """Test backspace preference validation."""
        with pytest.raises(ValueError, match="Backspace must be either"):
            self.mapper.set_backspace_preference(b"\x05")

    def test_clear_backspace_cache(self):
        """Test clearing backspace cache."""
        self.mapper.set_backspace_preference(b"\x08")
        assert self.mapper.map_key("backspace") == b"\x08"

        self.mapper.clear_backspace_cache()
        # Should revert to default
        assert self.mapper.map_key("backspace") == b"\x7f"

    def test_case_insensitive_keys(self):
        """Test that key names are case insensitive."""
        assert self.mapper.map_key("ENTER") == b"\r"
        assert self.mapper.map_key("Enter") == b"\r"
        assert self.mapper.map_key("LEFT") == b"\x1b[D"
        assert self.mapper.map_key("Left") == b"\x1b[D"

    def test_whitespace_handling(self):
        """Test that whitespace is stripped from key names."""
        assert self.mapper.map_key(" enter ") == b"\r"
        assert self.mapper.map_key("\ttab\t") == b"\t"
        assert self.mapper.map_key("  ctrl+a  ") == b"\x01"

    def test_invalid_keys(self):
        """Test error handling for invalid keys."""
        with pytest.raises(ValueError, match="Unknown key"):
            self.mapper.map_key("invalid_key")

        with pytest.raises(ValueError, match="Unknown key"):
            self.mapper.map_key("ctrl+")

        with pytest.raises(ValueError, match="Unsupported key combination"):
            self.mapper.map_key("ctrl+1")  # Numbers not supported

        with pytest.raises(ValueError, match="Unsupported key combination"):
            self.mapper.map_key("ctrl+invalid")

    def test_non_ascii_character_handling(self):
        """Test that non-ASCII characters are properly rejected."""
        with pytest.raises(ValueError, match="Non-ASCII character not supported"):
            self.mapper.map_key("ñ")

        with pytest.raises(ValueError, match="Non-ASCII character not supported"):
            self.mapper.map_key("€")

        with pytest.raises(ValueError, match="Non-ASCII character not supported"):
            self.mapper.map_key("🎯")

    def test_get_supported_keys(self):
        """Test getting list of supported keys."""
        supported = self.mapper.get_supported_keys()

        # Check that basic keys are included
        assert "enter" in supported
        assert "tab" in supported
        assert "esc" in supported
        assert "backspace" in supported

        # Check that single characters are included
        assert "a" in supported
        assert "z" in supported
        assert "0" in supported
        assert "9" in supported
        assert "!" in supported

        # Check that Ctrl combinations are included
        assert "ctrl+a" in supported
        assert "ctrl+z" in supported

        # Check that Alt combinations are included
        assert "alt+a" in supported
        assert "alt+z" in supported

        # Check that modified arrows are included
        assert "ctrl+left" in supported
        assert "shift+right" in supported

        # Should be sorted
        assert supported == sorted(supported)

    def test_modifier_edge_cases(self):
        """Test edge cases in modifier handling."""
        # Test multiple modifiers in different orders (should normalize)
        assert self.mapper.map_key("ctrl+shift+left") == b"\x1b[1;6D"
        assert self.mapper.map_key("shift+ctrl+left") == b"\x1b[1;6D"  # Same result

        # Alt+Ctrl should work both ways
        assert self.mapper.map_key("alt+ctrl+right") == b"\x1b[1;7C"
        assert self.mapper.map_key("ctrl+alt+right") == b"\x1b[1;7C"  # Same result

    def test_comprehensive_key_coverage(self):
        """Test that all documented keys from spec work correctly."""
        # From voice_tui_spec.md Section 5
        test_cases = [
            ("enter", b"\r"),
            ("tab", b"\t"),
            ("shift+tab", b"\x1b[Z"),
            ("esc", b"\x1b"),
            ("left", b"\x1b[D"),
            ("right", b"\x1b[C"),
            ("up", b"\x1b[A"),
            ("down", b"\x1b[B"),
            ("home", b"\x1b[H"),
            ("end", b"\x1b[F"),
            ("pgup", b"\x1b[5~"),
            ("pgdn", b"\x1b[6~"),
            ("alt+m", b"\x1b" + b"m"),
            ("ctrl+a", b"\x01"),
            ("ctrl+c", b"\x03"),
            ("ctrl+right", b"\x1b[1;5C"),
            ("ctrl+left", b"\x1b[1;5D"),
            ("shift+right", b"\x1b[1;2C"),
            ("shift+left", b"\x1b[1;2D"),
        ]

        for key, expected in test_cases:
            result = self.mapper.map_key(key)
            assert result == expected, (
                f"Key '{key}' mapped to {result!r}, expected {expected!r}"
            )
