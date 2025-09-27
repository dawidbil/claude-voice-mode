# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Voice-to-TUI Keystroke Injector** for Claude Code. The project spawns Claude Code under a PTY (Linux) or ConPTY (Windows) and injects keystrokes or paste payloads from speech-to-text streams.

**Important**: The `voice_tui_spec.md` file contains our current design specification and should be used as guidance, but we should feel free to adapt and evolve the approach as we discover better solutions during development.

## Development Setup

```bash
# Install dependencies using uv (required)
uv sync

# Development dependencies include type checking and linting
uv add --group dev basedpyright ruff

# Run type checking
uv run basedpyright

# Run linting
uv run ruff check
uv run ruff format
```

## Current Architecture Vision

Based on `voice_tui_spec.md` but adaptable as we develop:

### Core Components

1. **TuiSession**: Main API class for controlling spawned Claude Code process
   - Process lifecycle: `start()`, `stop()`, `is_alive()`, `resize()`
   - Input methods: `send_text()`, `send_key()`, `send_sequence()`, `paste()`

2. **Key Mapper**: Maps logical keys to terminal byte sequences
   - Standard keys: `enter`, `tab`, `shift+tab`, `esc`, arrows
   - Modified keys: `ctrl+right`, `alt+m`, etc.
   - Handle platform differences and backspace ambiguity

3. **Input Modes**:
   - Natural typing: human-like cadence with delays
   - Paste mode: fast injection, optionally with bracketed paste

4. **Platform Support**:
   - POSIX: PTY-based spawning
   - Windows: ConPTY via pywinpty/pexpect

5. **Wrapper Modes**:
   - Attached: mirrors TUI output, optional keyboard passthrough
   - Detached: headless operation for focus-independent voice control

### Technology Stack

**Core Dependencies**:
- `pexpect>=4.9` - Cross-platform process spawning
- `pywinpty>=2.0` - Windows ConPTY support

**Legacy Components** (in `legacy/` dir, may reuse selectively):
- `openai>=1.107.2` - Whisper API for speech-to-text
- `sounddevice>=0.5.2` - Audio capture
- `numpy>=2.3.3` - Audio processing

**Development Tools**:
- `basedpyright>=1.31.4` - Type checking
- `ruff>=0.13.0` - Linting and formatting

## Implementation Approach

### Design Philosophy
- Start simple, iterate based on real-world usage
- Prioritize cross-platform compatibility
- Focus on reliable keystroke injection first
- Add voice features incrementally

### Key Mapping Strategy
Follow xterm VT conventions where possible:
- `enter` → `\r`, `tab` → `\t`, `shift+tab` → `ESC[Z`
- Arrow keys and modified variants (`ctrl+right` → `ESC[1;5C`)
- Handle backspace detection (0x7F vs 0x08) dynamically

### Legacy Code Strategy
The `legacy/` directory contains a previous implementation:
- **Reusable**: Configuration patterns, logging utilities, transcription pipeline
- **Rebuild from scratch**: Claude process spawning and PTY management
- **Ask before reusing**: Check if legacy components fit current design

Before implementing features, examine `legacy/` equivalents and decide whether to adapt, reuse, or rebuild.

## Development Workflow

1. **Check `MVP_TODO.md` for current tasks and progress**
2. Reference `voice_tui_spec.md` for initial guidance
3. Check `legacy/` for existing implementations
4. Feel free to deviate from spec if we find better approaches
5. Use `uv` for all dependency management (never pip)
6. Write type hints compatible with basedpyright
7. Test on both POSIX and Windows when possible
8. **Update checkboxes in `MVP_TODO.md` as you complete tasks**

## Key Files

- **`MVP_TODO.md`** - **CURRENT DEVELOPMENT ROADMAP** - Start here for implementation tasks
- `voice_tui_spec.md` - Design specification (guidance, not gospel)
- `legacy/pyproject.toml` - Dependency patterns and ruff config
- `legacy/pyrightconfig.json` - Type checking configuration
- `legacy/README.md` - Previous implementation details
- `legacy/src/speech/` - Transcription components

## Common Commands

```bash
# Type checking
uv run basedpyright

# Linting and formatting
uv run ruff check
uv run ruff format

# Run tests (when implemented)
uv run pytest

# Legacy voice testing (for transcription components)
uv run python legacy/main.py --voice-test
```

## Configuration Approach

Based on spec but adaptable:
```python
# Initial config structure (can evolve)
@dataclass
class TuiSessionConfig:
    command: list[str] = field(default_factory=lambda: ["claude-code"])
    cwd: Optional[str] = None
    env: dict[str, str] = field(default_factory=dict)
    cols: int = 120
    rows: int = 32
    natural_typing_delay_ms: tuple[int, int] = (3, 15)  # min, max
    paste_mode: str = "raw"  # or "bracketed"
    encoding: str = "utf-8"
```

## Testing Strategy

- Unit tests for key mapping and timing
- Integration tests with dummy TUI processes
- Cross-platform testing (Ubuntu, Windows)
- Real-world testing with Claude Code

## Development Notes

- Never manually edit dependencies - use `uv add`/`uv remove`
- Prioritize working software over perfect architecture
- Document deviations from spec with reasoning
- Focus on the core PTY injection mechanism first
- Add voice transcription as a separate layer