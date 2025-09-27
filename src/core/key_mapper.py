"""Key mapping from logical key names to terminal byte sequences."""

from __future__ import annotations

import time


class KeyMapper:
    """Maps logical key names to terminal byte sequences."""

    # Core key mappings following xterm VT conventions
    _BASE_KEYS: dict[str, bytes] = {
        # Basic keys
        "enter": b"\r",
        "tab": b"\t",
        "esc": b"\x1b",
        "space": b" ",
        # Navigation keys
        "left": b"\x1b[D",
        "right": b"\x1b[C",
        "up": b"\x1b[A",
        "down": b"\x1b[B",
        "home": b"\x1b[H",
        "end": b"\x1b[F",
        "pgup": b"\x1b[5~",
        "pgdn": b"\x1b[6~",
        # Special combinations
        "shift+tab": b"\x1b[Z",  # Standard reverse tab
    }

    # Modifier codes for arrow keys and other modified sequences
    # Format: ESC[1;{modifier_code}{key_code}
    # Note: Keys are normalized (alphabetically sorted)
    _MODIFIER_CODES: dict[str, int] = {
        "shift": 2,
        "alt": 3,
        "alt+shift": 4,
        "ctrl": 5,
        "ctrl+shift": 6,
        "alt+ctrl": 7,
        "alt+ctrl+shift": 8,
    }

    # Arrow key codes for modified variants
    _ARROW_CODES: dict[str, str] = {
        "left": "D",
        "right": "C",
        "up": "A",
        "down": "B",
    }

    def __init__(self) -> None:
        """Initialize key mapper with backspace detection cache."""
        self._backspace_cache: bytes | None = None
        self._backspace_cache_time: float = 0
        self._cache_duration: float = 300  # 5 minutes

    def map_key(self, key: str) -> bytes:
        """Map a logical key name to terminal byte sequence.

        Args:
            key: Logical key name (e.g., "enter", "ctrl+c", "alt+m")

        Returns:
            Byte sequence to send to terminal

        Raises:
            ValueError: If key is not recognized
        """
        original_key = key.strip()
        key = key.lower().strip()

        # Handle backspace with detection
        if key == "backspace":
            return self._get_backspace_sequence()

        # Check base keys first
        if key in self._BASE_KEYS:
            return self._BASE_KEYS[key]

        # Handle single characters (letters, numbers, symbols)
        # Preserve original case for single characters
        if len(original_key) == 1:
            try:
                return original_key.encode("ascii")
            except UnicodeEncodeError:
                raise ValueError(f"Non-ASCII character not supported: {original_key!r}")

        # Handle combinations with modifiers
        if "+" in key:
            return self._map_modified_key(key)

        raise ValueError(f"Unknown key: {key}")

    def _map_modified_key(self, key: str) -> bytes:
        """Map modified key combinations.

        Args:
            key: Key with modifiers (e.g., "ctrl+left", "shift+right")

        Returns:
            Byte sequence for modified key

        Raises:
            ValueError: If key combination is not supported
        """
        # Split into modifiers and base key
        parts = key.split("+")
        if len(parts) < 2:
            raise ValueError(f"Unknown key: {key}")

        base_key = parts[-1]
        modifier_parts = parts[:-1]

        # Validate base key is not empty
        if not base_key:
            raise ValueError(f"Unknown key: {key}")

        # Handle Ctrl+letter combinations (Ctrl+A through Ctrl+Z)
        if (
            len(modifier_parts) == 1
            and modifier_parts[0] == "ctrl"
            and len(base_key) == 1
        ):
            if "a" <= base_key <= "z":
                # Ctrl+A = 0x01, Ctrl+B = 0x02, etc.
                ctrl_code = ord(base_key) - ord("a") + 1
                return bytes([ctrl_code])

        # Handle Alt+letter combinations
        if (
            len(modifier_parts) == 1
            and modifier_parts[0] == "alt"
            and len(base_key) == 1
        ):
            if "a" <= base_key <= "z":
                # Alt+letter = ESC + letter
                return b"\x1b" + base_key.encode("ascii")

        # Normalize modifier order (sort alphabetically for consistent lookup)
        normalized_modifiers = "+".join(sorted(modifier_parts))

        # Handle modified arrow keys
        if (
            base_key in self._ARROW_CODES
            and normalized_modifiers in self._MODIFIER_CODES
        ):
            modifier_code = self._MODIFIER_CODES[normalized_modifiers]
            arrow_code = self._ARROW_CODES[base_key]
            return f"\x1b[1;{modifier_code}{arrow_code}".encode("ascii")

        # Handle other modified keys (extend as needed)
        if normalized_modifiers == "shift" and base_key in ["home", "end"]:
            # Shift+Home, Shift+End (common terminal sequences)
            if base_key == "home":
                return b"\x1b[1;2H"
            elif base_key == "end":
                return b"\x1b[1;2F"

        raise ValueError(f"Unsupported key combination: {key}")

    def _get_backspace_sequence(self) -> bytes:
        """Get backspace sequence, using cached value if available.

        Returns:
            Backspace byte sequence (0x7F or 0x08)
        """
        # Check if we have a valid cached backspace sequence
        current_time = time.time()
        if (
            self._backspace_cache is not None
            and current_time - self._backspace_cache_time < self._cache_duration
        ):
            return self._backspace_cache

        # Default to DEL (0x7F) - most common for modern terminals
        # This can be overridden by backspace detection
        default_backspace = b"\x7f"
        self._backspace_cache = default_backspace
        self._backspace_cache_time = current_time
        return default_backspace

    def set_backspace_preference(self, backspace_bytes: bytes) -> None:
        """Set the preferred backspace sequence after detection.

        Args:
            backspace_bytes: The detected backspace sequence (0x7F or 0x08)
        """
        if backspace_bytes not in (b"\x7f", b"\x08"):
            raise ValueError("Backspace must be either 0x7F (DEL) or 0x08 (BS)")

        self._backspace_cache = backspace_bytes
        self._backspace_cache_time = time.time()

    def clear_backspace_cache(self) -> None:
        """Clear the backspace detection cache."""
        self._backspace_cache = None
        self._backspace_cache_time = 0

    def get_supported_keys(self) -> list[str]:
        """Get list of all supported key names.

        Returns:
            List of supported logical key names
        """
        keys = list(self._BASE_KEYS.keys())
        keys.append("backspace")

        # Add single characters (letters, numbers, common symbols)
        for char in "abcdefghijklmnopqrstuvwxyz0123456789":
            keys.append(char)

        # Add common symbols
        for char in "!@#$%^&*()-_=+[]{}\\|;:'\",.<>/?`~":
            keys.append(char)

        # Add Ctrl+letter combinations
        for letter in "abcdefghijklmnopqrstuvwxyz":
            keys.append(f"ctrl+{letter}")

        # Add Alt+letter combinations
        for letter in "abcdefghijklmnopqrstuvwxyz":
            keys.append(f"alt+{letter}")

        # Add modified arrow keys
        for modifier in self._MODIFIER_CODES:
            for arrow in self._ARROW_CODES:
                keys.append(f"{modifier}+{arrow}")

        # Add other modified keys
        keys.extend(["shift+home", "shift+end"])

        return sorted(keys)
