# MVP TODO: Voice-to-TUI Keystroke Injector

**Project Goal**: Create a voice-controlled interface for Claude Code that spawns the TUI under a PTY/ConPTY and injects keystrokes from speech-to-text transcription.

**MVP Definition**: Voice command "Angel, help me with this code" gets transcribed and injected into Claude Code as keystrokes, working cross-platform with focus-independent operation.

## Progress Tracking

### Phase 0: Setup and Configuration ✅
- [x] **Core Dependencies** - Added pexpect>=4.9, pywinpty>=2.0
- [x] **Configuration Classes** (`src/core/config.py`)
  - [x] TuiSessionConfig - Process, terminal, and input mode configuration
  - [x] VoiceConfig - Wake words, audio, and speech-to-text configuration
  - [x] InputModeConfig - Natural typing and paste mode configuration
- [x] **Development Environment** - Type checking, linting, testing setup

### Phase 1: Core PTY/ConPTY Infrastructure ⏳
- [ ] **TuiSession Class** (`src/core/session.py`)
  - [ ] `start()` - spawn Claude Code under PTY/ConPTY using pexpect
  - [ ] `stop()` - graceful shutdown with timeout
  - [ ] `is_alive()` - process health check
  - [ ] `resize(cols, rows)` - terminal window size propagation
  - [ ] Basic error handling and cleanup
  - [ ] Cross-platform support (Linux PTY, Windows ConPTY)

- [x] **Key Mapper Module** (`src/core/key_mapper.py`)
  - [x] Essential keys: `enter` → `\r`, `tab` → `\t`, `shift+tab` → `ESC[Z`
  - [x] Arrow keys: `left/right/up/down` → `ESC[D/C/A/B`
  - [x] Modified keys: `ctrl+left/right` → `ESC[1;5D/C`, `alt+m` → `ESC+m`
  - [x] Backspace detection and caching (0x7F vs 0x08 probe)
  - [x] Support for modifier combinations (`;2` Shift, `;5` Ctrl, etc.)
  - [x] Single character mapping (a-z, A-Z, 0-9, symbols with case preservation)
  - [x] Comprehensive unit tests (20 test cases, 100% coverage)

- [ ] **Input Controller** (`src/core/input_modes.py`)
  - [ ] Natural typing mode with configurable delays (3-15ms between chars)
  - [ ] Paste mode for fast text injection
  - [ ] UTF-8 safe character handling (no split codepoints)
  - [ ] Large payload chunking (≤64 KiB writes)

### Phase 2: Voice Integration (MVP CRITICAL) 🎯
- [ ] **Speech-to-Text Integration** (`src/voice/transcription.py`)
  - [ ] Adapt `legacy/src/speech/whisper_client.py` for Whisper API
  - [ ] Mock transcription provider for testing/offline mode
  - [ ] Error handling for API failures
  - [ ] Async transcription processing

- [ ] **Audio Capture** (`src/voice/recorder.py`)
  - [ ] Adapt `legacy/src/speech/recorder.py` for continuous audio
  - [ ] Voice Activity Detection (VAD) for speech boundaries
  - [ ] 16kHz mono audio capture with 64ms chunks
  - [ ] Silence detection (1.5s timeout for natural boundaries)

- [ ] **Command Processing** (`src/voice/processor.py`)
  - [ ] Wake word detection ("Angel" or configurable)
  - [ ] Command extraction (remove wake word, clean text)
  - [ ] Command queue for async processing
  - [ ] Integration with TuiSession for keystroke injection

### Phase 3: Testing and Integration ✅
- [ ] **Test Infrastructure** (`src/testing/`)
  - [ ] Simple terminal spawner for keystroke verification
  - [ ] Mock voice input generator for automated testing
  - [ ] Integration test with actual Claude Code
  - [ ] Cross-platform test runner

- [ ] **Basic Wrapper** (`src/wrapper/controller.py`)
  - [ ] Spawn Claude Code and mirror output to stdout
  - [ ] Accept voice commands and inject as keystrokes
  - [ ] Terminal resize propagation
  - [ ] Basic status display (listening/processing states)

### Phase 4: Enhanced Features 🚀
- [ ] **Detached Mode** - Focus-independent operation
  - [ ] Headless mode that continues voice injection
  - [ ] Attach/detach without restarting child process
  - [ ] External viewer support (optional)

- [ ] **Keyboard Passthrough** - Local input forwarding
  - [ ] Forward local keystrokes to child when focused
  - [ ] Escape chord to disable passthrough (`Ctrl+Shift+\`)
  - [ ] Coexistence with voice commands

## Technical Architecture

### File Structure
```
src/
├── core/
│   ├── __init__.py
│   ├── session.py      # TuiSession class - main PTY/ConPTY interface
│   ├── key_mapper.py   # Logical key → terminal byte sequences
│   └── input_modes.py  # Natural typing vs paste mode timing
├── platform/
│   ├── __init__.py
│   ├── pty_spawn.py    # Cross-platform process spawning (pexpect)
│   └── terminal.py     # Terminal utilities and capabilities
├── voice/
│   ├── __init__.py
│   ├── transcription.py # Speech-to-text (adapt from legacy)
│   ├── recorder.py      # Audio capture and VAD (adapt from legacy)
│   └── processor.py     # Wake word detection and command extraction
├── wrapper/
│   ├── __init__.py
│   ├── controller.py   # Main wrapper logic and state machine
│   └── modes.py        # Attach/detach mode implementations
└── testing/
    ├── __init__.py
    ├── mock_voice.py   # Simulated voice input for testing
    └── test_terminal.py # Simple terminal for keystroke verification
```

### Configuration Structure
```python
@dataclass
class TuiSessionConfig:
    command: list[str] = field(default_factory=lambda: ["claude-code"])
    cwd: Optional[str] = None
    env: dict[str, str] = field(default_factory=dict)
    cols: int = 120
    rows: int = 32
    natural_min_delay_ms: int = 3
    natural_max_delay_ms: int = 15
    backspace_pref: str = "auto"  # "auto" | "del" | "bs"
    paste_mode: str = "raw"       # "raw" | "bracketed"
    encoding: str = "utf-8"

@dataclass
class VoiceConfig:
    wake_words: list[str] = field(default_factory=lambda: ["angel"])
    sample_rate: int = 16000
    vad_threshold: float = 0.01
    silence_timeout_s: float = 1.5
    whisper_model: str = "whisper-1"
    mock_mode: bool = False  # True when no OPENAI_API_KEY
```

## Development Strategy

### Testing Approach
1. **Unit Tests**: Key mapping, timing, UTF-8 handling
2. **Integration Tests**: Spawn dummy terminals, verify keystroke delivery
3. **Voice Pipeline Tests**: Mock audio → transcription → command extraction
4. **End-to-End Tests**: Full voice → Claude Code interaction

### Legacy Code Integration
**Reuse from `legacy/`:**
- `src/speech/whisper_client.py` - Whisper API integration
- `src/speech/recorder.py` - Audio capture and VAD
- `src/config/settings.py` - Configuration patterns
- `src/utils/logger.py` - Logging utilities
- `pyproject.toml` - Dependency patterns and ruff config

**Rebuild from scratch:**
- Claude process spawning (use PTY/ConPTY properly)
- Keystroke injection mechanism
- Terminal control and capabilities

### Implementation Order
1. **Core PTY injection** - Get basic text/keys working
2. **Voice pipeline** - Speech → commands (MVP requirement)
3. **Integration** - Connect voice to PTY injection
4. **Testing** - Verify cross-platform functionality
5. **Enhancement** - Detached mode, passthrough, etc.

## Success Criteria

### MVP Complete When:
- [ ] Voice command "Angel, help me debug this function" transcribes and reaches Claude Code
- [ ] Works on both Windows (ConPTY) and Linux (PTY)
- [ ] Special keys work: Tab, Shift+Tab, Enter, Arrows, Ctrl+combinations
- [ ] Natural typing timing feels human-like
- [ ] Large text paste works without corruption
- [ ] Graceful fallback when voice API unavailable (mock mode)
- [ ] Focus-independent operation (works when other windows focused)
- [ ] Clean shutdown and resource cleanup

### Quality Gates:
- [ ] Cross-platform tests pass
- [ ] No memory leaks in long-running sessions
- [ ] Voice latency < 4 seconds (speech end → Claude receives command)
- [ ] Handles Claude Code restarts gracefully
- [ ] Proper error messages for common failure modes

## Session Handoff Instructions

### For New Claude Code Sessions:
1. Read this document first to understand current progress
2. Check `src/` directory for implemented components
3. Run existing tests to verify current functionality
4. Continue from the first unchecked item in Phase progression
5. Update checkboxes as you complete tasks
6. Add any discoveries or changes to this document

### Development Commands:
```bash
# Setup
uv sync

# Type checking
uv run pyright

# Linting
uv run ruff check
uv run ruff format

# Testing (when implemented)
uv run pytest

# Legacy voice testing
uv run python legacy/main.py --voice-test
```

### Dependencies to Add:
```bash
# Core dependencies
uv add pexpect>=4.9
uv add pywinpty>=2.0  # Windows ConPTY

# Voice dependencies (from legacy)
uv add openai>=1.107.2
uv add sounddevice>=0.5.2
uv add numpy>=2.3.3

# Development dependencies
uv add --group dev pytest
uv add --group dev pytest-asyncio
```

---

**Last Updated**: Session initialization
**Next Priority**: Implement TuiSession class with basic PTY spawning