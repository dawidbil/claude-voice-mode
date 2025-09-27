# Voice-to-TUI Keystroke Injector

**Target app:** Claude Code (TUI)\
**Platforms:** Ubuntu (POSIX PTY), Windows (ConPTY via
pywinpty/pexpect)\
**Language:** Python 3.10+\
**Scope:** Spawn the TUI yourself, own its terminal, and inject
keystrokes or paste payloads that come from an existing speech-to-text
stream.

## 1) Goals and Non-Goals

### Goals

-   Spawn Claude Code under a PTY (Linux) or ConPTY (Windows) that our
    process owns.
-   Provide two input modes:
    1.  **Natural typing**: stream characters with human-like cadence.
    2.  **Paste speed**: inject entire chunks quickly, optionally
        bracketed paste.
-   Expose **high-level key commands** for non-text actions (Enter, Tab,
    Shift+Tab, Esc, Alt+M, arrows, etc.).
-   Offer a simple programmatic API and an optional CLI wrapper.

### Non-Goals

-   Use existing speech-to-text to get the input.
-   GUI input synthesis (no OS-level SendInput or focus hacks).
-   Full terminal emulation for screen parsing beyond basic health
    checks.

------------------------------------------------------------------------

## 2) Architecture Overview

### Components

1.  **Session Manager**
    -   Spawns the child process (Claude Code) attached to a PTY/ConPTY.
    -   Exposes `send_text`, `send_key`, `send_sequence`, `paste`.
    -   Handles resize, lifecycle, stdout/stderr tee for logging.
2.  **Key Mapper**
    -   Maps logical key symbols to terminal byte sequences
        (xterm-style).
    -   Distinguishes plain keys vs modified variants (Shift/Alt/Ctrl).
3.  **Input Mode Controller**
    -   Natural typing mode with jittered cadence.
    -   Paste mode with optional bracketed paste wrapping.
4.  **Platform Abstraction**
    -   **POSIX:** `pty`, `termios`, `tty`, `selectors` (or `asyncio`).
    -   **Windows:** ConPTY via **pexpect** (which uses **pywinpty**) or
        direct **pywinpty**.
    -   Unified API regardless of platform.
5.  **Health & Capability**
    -   Detect backspace behavior (0x7F vs 0x08) and cache.
    -   Manage terminal window size propagation.
    -   Optional: probe for bracketed paste handling, with safe
        fallback.

------------------------------------------------------------------------

## 3) Python Dependencies

-   **Core:** `pexpect>=4.9`
    -   POSIX: uses native PTY.
    -   Windows: uses pywinpty/ConPTY under the hood on modern Windows.
-   **Optional low-level (POSIX only):** `pty`, `os`, `termios`, `tty`,
    `selectors`
-   **Windows direct path (optional):** `pywinpty>=2.0`
-   **Concurrency:** `asyncio` or `anyio`
-   **Typing/structs:** `pydantic` (optional, for config schemas)

Recommendation: default to **pexpect** for a single cross-platform spawn
path. Only drop to low-level PTY/pywinpty if you need extra control.

------------------------------------------------------------------------

## 4) Public API (Python)

``` text
class TuiSessionConfig:
  command: list[str]          # e.g. ["claude-code"]
  cwd: Optional[str]
  env: dict[str, str]         # merged onto os.environ
  cols: int                   # initial terminal width
  rows: int                   # initial terminal height
  natural_min_delay_ms: int   # typing cadence lower bound (default: 3)
  natural_max_delay_ms: int   # typing cadence upper bound (default: 15)
  backspace_pref: str         # "del" (0x7F) or "bs" (0x08) or "auto"
  paste_mode: str             # "raw" | "bracketed" | "auto"
  encoding: str               # "utf-8"

class TuiSession:
  start() -> None
  stop(graceful_timeout_s: float = 3.0) -> None
  is_alive() -> bool
  resize(cols: int, rows: int) -> None

  # Input primitives
  send_text(text: str, mode: Literal["natural","paste"]="natural") -> None
  send_key(key: str) -> None                # logical key name, see Key Map
  send_sequence(bytestr: bytes) -> None     # raw escape bytes
  paste(payload: str) -> None               # explicit paste action

  # Observability (optional)
  read_stdout_nonblocking(max_bytes: int = 4096) -> bytes
  drain_until(pattern: bytes, timeout_s: float) -> bytes
```

**Key guarantees** - `send_text(..., "natural")` will respect cadence
limits and UTF-8. - `send_text(..., "paste")` uses `paste_mode` setting:
raw burst or bracketed paste. - `send_key("shift+tab")` sends `ESC [ Z`
on both platforms. - `stop()` cleans up the PTY/ConPTY and the child
process reliably.

------------------------------------------------------------------------

## 5) Key Map (Logical → Bytes)

Unless otherwise noted, sequences follow xterm VT conventions which most
TUIs adhere to. All bytes are UTF-8 safe.

  -----------------------------------------------------------------------------------
  Logical key                 Bytes (C-style)                         Notes
  --------------------------- --------------------------------------- ---------------
  `enter`                     `` | Some apps accept ` `; prefer ``.   

  `tab`                       ``                                      

  `shift+tab`                 `[Z`                                   Standard
                                                                      reverse-tab
                                                                      sequence.

  `esc`                       ``                                     

  `backspace` (DEL)           ``                                     Fallback: ``
                                                                      if detected.

  `left`                      `[D`                                   

  `right`                     `[C`                                   

  `up`                        `[A`                                   

  `down`                      `[B`                                   

  `home`                      `[H`                                   

  `end`                       `[F`                                   

  `pgup`                      `[5~`                                  

  `pgdn`                      `[6~`                                  

  `alt+m`                     `` + `m`                               ESC prefix plus
                                                                      lowercase
                                                                      letter.

  `ctrl+<A..Z>`               `..`                                  `ctrl+a`=``,
                                                                      `ctrl+c`=``,
                                                                      etc.

  `ctrl+right`                `[1;5C`                                Modified arrows
                                                                      (xterm style).

  `ctrl+left`                 `[1;5D`                                

  `shift+right`               `[1;2C`                                

  `shift+left`                `[1;2D`                                
  -----------------------------------------------------------------------------------

Modifier table for arrows: `;2` Shift, `;3` Alt, `;5` Ctrl, `;6`
Shift+Ctrl, `;7` Alt+Ctrl, `;8` Shift+Alt, `;9` Shift+Alt+Ctrl.

**Special note:** Many terminals do not provide distinct sequences for
Shift+Enter or Shift+Tab variants other than reverse tab `[Z`. Do not
rely on Shift+Enter being distinguishable.

------------------------------------------------------------------------

## 6) Input Modes

### 6.1 Natural Typing

-   Send characters one by one with randomized delay between
    `natural_min_delay_ms` and `natural_max_delay_ms`.
-   Always encode as UTF-8. Normalize smart quotes/em dashes if the
    target app struggles.
-   Handle backspace compatibility:
    -   If `backspace_pref="auto"`, send an initial backspace probe:
        -   Write `a` then backspace byte. If echoed char is removed as
            expected, cache that code; else try the alternate and cache.
-   Do not split multi-byte UTF-8 characters; send full codepoints
    intact.

### 6.2 Paste Speed

-   **raw**: write the entire payload without inter-character delay.
-   **bracketed**: wrap payload in bracketed paste delimiters:
    -   Start: `[200~`
    -   End: `[201~`
-   **auto** policy:
    -   If the target app has enabled bracketed paste, the delimiters
        will be handled; otherwise they would echo as text. To avoid
        pollution, default to **raw** unless you positively know the app
        supports bracketed paste, or provide a user toggle.
-   Large payloads: chunk to ≤64 KiB writes to avoid internal pipe
    backpressure.

------------------------------------------------------------------------

## 7) Process Spawning

### Preferred: `pexpect`

-   **POSIX**:
    `pexpect.spawn(cmd, dimensions=(rows, cols), env=env, cwd=cwd, encoding=None)`
    -   Get child fd via `child.fileno()`.
-   **Windows**: `pexpect.spawn` uses pywinpty/ConPTY on modern Windows;
    no extra work needed.

**Behavior** - No need to flip parent TTY to raw; child runs in its own
PTY. - For resize, call `child.setwinsize(rows, cols)` (POSIX) and
`child.setwinsize` on Windows which relays to ConPTY.

### Alternative (advanced control)

-   **POSIX**: manual `pty.fork()`, set child session leader,
    `os.execvp`.
-   **Windows**: direct **pywinpty** `PTYProcess` with ConPTY backend.
-   Use only if you need lower-level hooks not offered by pexpect.

------------------------------------------------------------------------

## 8) Resize Handling

-   Expose a `resize(cols, rows)` API that:
    -   POSIX: calls `child.setwinsize(rows, cols)`.
    -   Windows: pexpect relays to ConPTY resize.
-   Optionally watch host window size changes and propagate.

------------------------------------------------------------------------

## 9) Error Handling & Recovery

-   **Child exit**: `is_alive()` must reflect real state; further sends
    raise a controlled exception.
-   **Broken pipe/backpressure**: catch write errors, retry with smaller
    chunks, or surface a clear error.
-   **Encoding errors**: replace ill-formed sequences with `'?'` or
    strip; log occurrences.
-   **Backspace mismatch**: run probe on first use when `auto`; cache
    result.
-   **Paste pollution**: if bracketed paste delimiters appear in output,
    fall back to raw and flag capability mismatch.

------------------------------------------------------------------------

## 10) Security & Isolation

-   Never stuff bytes into foreign TTYs (`TIOCSTI`); spawn and own the
    PTY.
-   Do not elevate privileges to run the child.
-   Redact sensitive output in logs when enabled.
-   Optional: sandbox environment variables passed to the child.

------------------------------------------------------------------------

## 11) Configuration

Example YAML (consumed into `TuiSessionConfig`):

``` yaml
command: ["claude-code"]
cwd: null
env: {}
cols: 120
rows: 32
natural_min_delay_ms: 3
natural_max_delay_ms: 15
backspace_pref: "auto"      # "auto" | "del" | "bs"
paste_mode: "raw"           # "raw" | "bracketed" | "auto"
encoding: "utf-8"
```

------------------------------------------------------------------------

## 12) Operational Scenarios

1.  **Single utterance, submit**
    -   `send_text(transcript, mode="natural")`
    -   `send_key("enter")`
2.  **Long paragraph without auto-submit**
    -   `send_text(transcript, mode="paste")`
    -   No trailing Enter; user confirms separately.
3.  **Navigate then type**
    -   `send_key("esc")` → `send_key("shift+tab")` →
        `send_text("search: ")`
4.  **Wordwise navigation**
    -   `send_key("ctrl+left")`, `send_key("ctrl+right")`
5.  **Alt-modified letter command**
    -   `send_key("alt+m")`

------------------------------------------------------------------------

## 13) Testing Plan

### Unit

-   Key map emits exact byte sequences for:
    -   `enter`, `tab`, `shift+tab`, `esc`, `alt+m`, arrows, modified
        arrows, ctrl letters.
-   Natural mode timing within configured bounds; no split UTF-8
    codepoints.
-   Paste mode wraps or not based on policy.

### Integration (POSIX & Windows)

-   Spawn a known echo TUI (e.g., a tiny test harness) and verify:
    -   Backspace deletes previously sent char using cached code.
    -   Shift+Tab arrives as `ESC [ Z`.
    -   Ctrl+Right arrives as `ESC [ 1 ; 5 C`.
    -   Large paste payloads arrive intact.
    -   Resize delivered and recognized by the child (SIGWINCH or
        equivalent).

### Regression

-   If bracketed paste is enabled in the child, confirm that delimiters
    are not echoed literally.
-   Kill child mid-stream; verify clean error propagation.

------------------------------------------------------------------------

## 14) Performance Considerations

-   Natural mode: default 3--15 ms per char; cap bursts to avoid UI lag.
-   Paste mode: chunk writes at ≤64 KiB with short flush yields.
-   Avoid synchronous `sleep` in the event loop; use async timers.

------------------------------------------------------------------------

## 15) Extensibility

-   Add **hot phrases** mapping to key macros (e.g., "cancel" →
    `ctrl+c`).
-   Optional **mouse reporting** if needed later:
    -   Enable with `ESC [ ? 1002 h` and `ESC [ ? 1006 h` for SGR mode.
    -   Not required for initial scope.

------------------------------------------------------------------------

## 16) Known Terminal Quirks

-   Distinct Shift+Enter is not standardized; do not depend on it.
-   Some apps treat `\n` differently from `\r`. Prefer `\r` for Enter.
-   Backspace ambiguity (`\x7f` vs `\x08`) must be probed and cached.
-   On Windows, ensure ConPTY path is active (modern OS). `pexpect`
    handles this automatically when available.

------------------------------------------------------------------------

## 17) Minimal CLI (optional)

    voice-tui spawn -- cols 120 --rows 32 -- claude-code
    voice-tui type --mode natural "run tests"
    voice-tui key enter
    voice-tui key shift+tab
    voice-tui key alt+m
    voice-tui paste "long multiline payload..."
    voice-tui resize 160 40
    voice-tui stop

------------------------------------------------------------------------

## 18) Logging

-   Levels: INFO for lifecycle, DEBUG for key/send events, TRACE for raw
    I/O (optional).
-   Redact: environment values and any text flagged as sensitive by
    caller.
-   Rotate logs, keep last N files.

------------------------------------------------------------------------

## 19) Acceptance Criteria

-   Works on Ubuntu 24.04 and Windows 10/11 with ConPTY.
-   Can deliver `shift+tab`, `alt+m`, `esc` as distinct commands.
-   Two modes function as designed; paste supports large payloads
    without corruption.
-   Backspace behavior correct for the target TUI.
-   No reliance on external terminal multiplexers or GUI input
    synthesis.

# Appendix: Visible Wrapper, Focus-Independent Control, and Input Pass‑Through

This appendix extends the **Voice‑to‑TUI Keystroke Injector** spec with requirements and design for a wrapper that:
- Spawns and **renders** a Claude Code TUI instance.
- Accepts **voice transcripts** and injects them as keystrokes (natural or paste).
- When the wrapper’s terminal is focused, **local keyboard input** is optionally passed through to the child TUI.
- Continues sending voice‑driven input even when **another window is focused** (focus‑independent operation).

Applies to Ubuntu (POSIX PTY) and Windows (ConPTY) with Python 3.10+ and the same dependency stack (prefer `pexpect`).

---

## A. Run Modes and Visibility

### A.1 Attached Mirror Mode (default on startup)
- The wrapper spawns Claude Code under a PTY/ConPTY and **mirrors** the child’s output to the wrapper’s stdout so the user sees the full TUI.
- **Keyboard pass‑through** can be enabled so local keystrokes in the focused wrapper terminal go to the child TUI.
- Window resizes in the wrapper terminal are forwarded to the child PTY.

### A.2 Detached Headless Mode
- The child TUI remains running; the wrapper **stops mirroring** to stdout and disables keyboard pass‑through.
- Voice injection continues regardless of focus.
- The user can **re‑attach** later without restarting the child.

### A.3 External Viewer (optional)
- A separate viewer process or terminal can subscribe via IPC (local socket/pipe) and render the child’s ANSI stream in another window.
- Multiple viewers are allowed but out of scope for the initial milestone. A single viewer is sufficient.

---

## B. Focus Independence and Input Policy

- **Voice input** never depends on which OS window is focused. The wrapper owns the PTY and writes bytes directly.
- **Keyboard pass‑through** only applies when the wrapper terminal is focused and enabled. When unfocused, the wrapper **does not** synthesize OS keystrokes; it continues using the PTY channel.
- Provide a **global hotkey** for push‑to‑talk or toggling listening (platform‑specific implementation, see Section H).

---

## C. API Additions

Extend `TuiSession` with the following methods and behaviors.

```text
class TuiSession:
  attach(stdout: bool = True, stdin_passthrough: bool = False) -> None
  detach() -> None
  set_keyboard_passthrough(enabled: bool) -> None
  on_output(callback: Callable[[bytes], None]) -> SubscriptionHandle
  record_to(path: str, raw: bool = True, strip_ansi_copy: Optional[str] = None) -> None
  stop_recording() -> None
```

**Semantics**
- `attach(...)` starts mirroring child→stdout. If `stdin_passthrough=True`, the wrapper reads the host keyboard and forwards bytes to the child.  
- `detach()` stops mirroring and keyboard pass‑through; the child continues running.
- `set_keyboard_passthrough(True)` toggles pass‑through while attached.
- `on_output(cb)` registers a callback for raw bytes from the child; used by an external viewer.
- `record_to(...)` tees output to disk (raw stream) and optionally writes a second, ANSI‑stripped file for greppable logs.

---

## D. Controller State Machine

```
[INIT] -> spawn child (PTY/ConPTY) -> [ATTACHED | DETACHED]

ATTACHED:
  - mirroring on
  - optional keyboard pass-through
  - voice injection always enabled
  Events:
    - toggle_passthrough -> ATTACHED (flip flag)
    - detach -> DETACHED
    - stop -> TERMINATED

DETACHED:
  - mirroring off
  - keyboard pass-through off
  - voice injection always enabled
  Events:
    - attach -> ATTACHED
    - stop -> TERMINATED

TERMINATED:
  - child exited or wrapper stopped
```

---

## E. Keyboard Pass‑Through Details

- When enabled, the wrapper reads from its **own** stdin in non‑blocking/raw mode and forwards bytes unchanged to the child PTY.  
- A **local escape chord** prevents trapping the user: default `Ctrl+Shift+\\` aborts pass‑through and returns control to the wrapper UI. The escape chord is intercepted and **not** forwarded.
- The logical key map defined in the base spec still applies for programmatic keys; pass‑through forwards literal terminal bytes.

---

## F. Voice Injection Coexistence

- Programmatic injection (voice) and manual typing (pass‑through) can occur concurrently. Implement a **send queue** with ordering guarantees:
  - All programmatic sends are enqueued with timestamp.
  - Pass‑through bytes are interleaved as they arrive.
  - To avoid mid‑grapheme splits, enqueue voice text as whole UTF‑8 codepoints.
- Optional **half‑duplex** policy: if voice is sending a large paste, temporarily buffer pass‑through until the paste completes to avoid UI contention.

---

## G. Resize Propagation

- While **attached**, the wrapper listens for terminal resizes and calls `setwinsize(rows, cols)` on the child.
- While **detached**, the child keeps its last known size; expose `resize(cols, rows)` API and a CLI command to change it remotely if needed.

---

## H. Global Hotkeys and Mic Control (Out of Scope to Implement Here, Required to Support)

- Provide hooks for platform‑specific global hotkeys to control listening:
  - **Linux/X11:** `python-xlib` or `pynput` to register a global combination.
  - **Wayland:** recommend using the DE’s hotkey daemon (e.g., `swaymsg`, `gsettings`) or a small helper binary; Wayland global grabs are restricted.
  - **Windows:** `pywin32` `RegisterHotKey` or the `keyboard` package.
- The wrapper exposes a minimal interface:
  - `start_listening()`, `stop_listening()`, `toggle_listening()`
  - Current listening state is reflected in the wrapper’s status line (see Section I).

---

## I. Minimal Wrapper UI (Text Status Line)

When **attached**, render a single‑line status bar above or below the mirrored TUI:
- `[LISTENING: ON/OFF] [MODE: NATURAL/PASTE] [PASSTHROUGH: ON/OFF] [REC: ON/OFF]`
- Toggle keys (local to wrapper, not forwarded):  
  - `F1` toggle listening  
  - `F2` toggle input mode (natural/paste)  
  - `F3` toggle keyboard pass‑through  
  - `F8` start/stop recording  
  - `F12` detach  
- These keys are handled by the wrapper and not forwarded to the child unless pass‑through is enabled and no conflict is detected.

---

## J. IPC for External Viewer (Optional)

- **Transport:** Unix domain socket (Linux) or Named Pipe (Windows).
- **Protocol:** length‑prefixed binary frames carrying raw PTY bytes and occasional control messages (`resize`, `closed`).  
- **Security:** path permissions limited to the current user; random nonce required as the first frame for subscription.

---

## K. Configuration Additions

```yaml
viewer:
  start_attached: true          # start in mirror mode
  keyboard_passthrough: false   # default pass-through on attach
  status_line: true             # show status line when attached
  escape_chord: "ctrl+shift+\\" # local escape to disable pass-through
hotkeys:
  listening_toggle: "<platform-specific>"
  mode_toggle: null             # optional global toggle
recording:
  raw_path: null                # if set, tee raw output
  strip_ansi_copy: null         # optional plain-text log path
```

---

## L. Testing and Acceptance (Additions)

### Focus‑independent operation
- With another app focused, voice injection still reaches the child TUI and updates are visible when attached or in the external viewer.

### Attach/Detach
- Toggling attach/detach does not restart or disrupt the child process.
- Resizes propagate only while attached.

### Keyboard pass‑through
- When enabled, local keystrokes drive the child TUI; when disabled, they control the wrapper only.
- Escape chord reliably disables pass‑through even during sustained paste.

### Recording and logs
- Raw stream file is byte‑identical to the PTY output.
- Optional ANSI‑stripped copy contains no escape sequences and preserves readable text.

### External viewer (if implemented)
- Viewer displays the TUI while unfocused or minimized; no dependence on OS focus.
- Disconnecting the viewer does not affect the child or controller.

---

## M. Failure Modes and Mitigations

- **Garbled output in Windows:** ensure VT processing is enabled by hosting inside Windows Terminal or flipping the console mode once at startup.
- **Double input:** disable pass‑through during large voice pastes or serialize via a send queue.
- **Lost resize on detach:** child keeps stale size; use `resize()` API if needed.
- **Hotkey conflicts:** allow user‑configurable bindings and show conflicts in the status line.
- **Wayland global hotkey limitations:** document DE‑specific setup; provide CLI toggles as fallback.

---

## N. Acceptance Criteria (Delta)

- The wrapper can run **headless** or **attached**, switching without restarting the child.
- Voice input works regardless of OS window focus.
- When attached with pass‑through enabled, local keyboard input reaches the child TUI. When disabled, it does not.
- Status line accurately reflects listening/mode/pass‑through/recording.
- Recording produces a byte‑faithful raw stream; optional plain‑text log strips ANSI safely.
- All behavior verified on Ubuntu 24.04 (xterm‑256color) and Windows 10/11 (ConPTY) with Claude Code.

# Legacy project

This project had already one implementation but it went in wrong way. The code is still available at legacy/ directory. Some things like ruff or pyright configs are correct and should be transferred, along with transcription code.

Each time when creating new feature check if it was implemented in the legacy mode and ask whether the old implementation should be used. For example, the spawning of claude process should be rebuild from scratch.