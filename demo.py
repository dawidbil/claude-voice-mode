#!/usr/bin/env python3
"""Demo script for TUI Session - Launch and interact with Claude Code.

This script demonstrates the core PTY functionality by spawning Claude Code
in a controlled environment and allowing real-time interaction with keystroke injection.

Usage:
    uv run python demo.py [--command CMD] [--size WIDTHxHEIGHT]

Examples:
    uv run python demo.py
    uv run python demo.py --command "python -i"
    uv run python demo.py --size 100x30
"""

import argparse
import sys
import threading
import time
from typing import NoReturn

from src.core.config import TuiSessionConfig, InputModeConfig
from src.core.session import TuiSession
from src.core.input_modes import InputModeController


class InteractiveTuiDemo:
    """Interactive demo for TUI session with Claude Code."""

    def __init__(self, config: TuiSessionConfig) -> None:
        """Initialize the demo with configuration."""
        self.config = config
        self.session = TuiSession(config)
        self.input_config = InputModeConfig(
            natural_min_delay_ms=3,
            natural_max_delay_ms=15,
        )
        self.input_controller = InputModeController(self.input_config, self.session)
        self.running = False
        self.output_thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the TUI session and demo interface."""
        print("Starting TUI Session Demo")
        print(f"Command: {' '.join(self.config.command)}")
        print(f"Terminal size: {self.config.cols}x{self.config.rows}")
        print(f"Working directory: {self.config.cwd or 'current'}")
        print("=" * 60)

        try:
            # Start the TUI session
            print("Starting TUI process...")
            self.session.start()

            if not self.session.is_alive():
                print("Failed to start TUI process!")
                return

            print("TUI process started successfully!")
            print("Starting output monitor...")

            # Start output monitoring in background thread
            self.running = True
            self.output_thread = threading.Thread(
                target=self._monitor_output,
                daemon=True
            )
            self.output_thread.start()

            print("Output from TUI process will appear below:")
            print("-" * 60)

            # Give a moment for initial output
            time.sleep(1.0)

            # Start interactive mode
            self._interactive_mode()

        except KeyboardInterrupt:
            print("\nInterrupted by user")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self._cleanup()

    def _monitor_output(self) -> None:
        """Monitor and display output from the TUI process."""
        while self.running and self.session.is_alive():
            try:
                output = self.session.read_output(timeout=0.5)
                if output:
                    # Print output with prefix to distinguish from our interface
                    for line in output.splitlines():
                        print(f"TUI> {line}")
                    # Ensure we flush immediately
                    sys.stdout.flush()
            except Exception as e:
                if self.running:  # Only show error if we're still running
                    print(f"Output monitor error: {e}")
                break

    def _interactive_mode(self) -> None:
        """Run interactive command mode."""
        print("Interactive Mode Started!")
        print("Commands:")
        print("  Type text directly - sent as natural typing")
        print("  :key <keyname> - send specific key (e.g., ':key enter', ':key ctrl+c')")
        print("  :paste <text> - paste text quickly")
        print("  :raw <text> - send text without delays")
        print("  :resize <cols>x<rows> - resize terminal")
        print("  :status - show session status")
        print("  :help - show this help")
        print("  :quit - exit demo")
        print("-" * 60)

        while self.running and self.session.is_alive():
            try:
                # Get user input
                user_input = input("demo> ").strip()

                if not user_input:
                    continue

                # Process commands
                if user_input == ":quit":
                    break
                elif user_input == ":help":
                    self._show_help()
                elif user_input == ":status":
                    self._show_status()
                elif user_input.startswith(":key "):
                    self._send_key(user_input[5:])
                elif user_input.startswith(":paste "):
                    self._paste_text(user_input[7:])
                elif user_input.startswith(":raw "):
                    self._send_raw_text(user_input[5:])
                elif user_input.startswith(":resize "):
                    self._resize_terminal(user_input[8:])
                else:
                    # Default: send as natural typing
                    self._send_natural_text(user_input)

            except EOFError:
                break
            except KeyboardInterrupt:
                print("\nUse ':quit' to exit gracefully")
                continue

    def _send_natural_text(self, text: str) -> None:
        """Send text with natural typing delays."""
        try:
            print(f"Sending with natural typing: '{text}'")

            # Estimate typing time for user feedback
            estimated_time = self.input_controller.estimate_typing_time(text)
            if estimated_time > 1.0:
                print(f"Estimated typing time: {estimated_time:.1f}s")

            self.input_controller.send_text_natural(text)
            print("Text sent")
        except Exception as e:
            print(f"Failed to send text: {e}")

    def _send_key(self, key: str) -> None:
        """Send a specific key."""
        try:
            print(f"Sending key: {key}")
            self.session.send_key(key)
            print("Key sent")
        except Exception as e:
            print(f"Failed to send key: {e}")

    def _paste_text(self, text: str) -> None:
        """Paste text quickly."""
        try:
            print(f"Pasting text: '{text}' ({len(text)} chars)")
            self.input_controller.send_text_paste(text)
            print("Text pasted")
        except Exception as e:
            print(f"Failed to paste text: {e}")

    def _send_raw_text(self, text: str) -> None:
        """Send text without delays."""
        try:
            print(f"Sending raw text: '{text}'")
            self.session.send_text(text)
            print("Raw text sent")
        except Exception as e:
            print(f"Failed to send raw text: {e}")

    def _resize_terminal(self, size_str: str) -> None:
        """Resize the terminal."""
        try:
            if 'x' not in size_str:
                print("Invalid size format. Use: WIDTHxHEIGHT (e.g., 120x30)")
                return

            width_str, height_str = size_str.split('x', 1)
            cols = int(width_str)
            rows = int(height_str)

            print(f"Resizing terminal to {cols}x{rows}")
            self.session.resize(cols, rows)
            print("Terminal resized")
        except ValueError:
            print("Invalid size format. Use numbers like: 120x30")
        except Exception as e:
            print(f"Failed to resize terminal: {e}")

    def _show_status(self) -> None:
        """Show current session status."""
        print("Session Status:")
        print(f"  Process alive: {self.session.is_alive()}")
        print(f"  Command: {' '.join(self.config.command)}")
        print(f"  Terminal size: {self.config.cols}x{self.config.rows}")
        print(f"  Working directory: {self.config.cwd or 'current'}")
        print(f"  Encoding: {self.config.encoding}")
        print(f"  Paste mode: {self.config.paste_mode}")
        print(f"  Natural typing range: {self.input_config.natural_min_delay_ms}-{self.input_config.natural_max_delay_ms}ms")

    def _show_help(self) -> None:
        """Show help information."""
        print("Demo Commands Help:")
        print("  <text>                  - Send text with natural typing delays")
        print("  :key <keyname>          - Send specific key")
        print("    Examples: :key enter, :key tab, :key ctrl+c, :key alt+m")
        print("  :paste <text>           - Paste text quickly (good for large text)")
        print("  :raw <text>             - Send text immediately without delays")
        print("  :resize <cols>x<rows>   - Resize terminal (e.g., :resize 120x30)")
        print("  :status                 - Show session status")
        print("  :help                   - Show this help")
        print("  :quit                   - Exit demo")
        print()
        print("Tips:")
        print("  - Natural typing simulates human-like delays between characters")
        print("  - Use :paste for large text blocks to avoid long delays")
        print("  - Try :key ctrl+c to interrupt running commands")
        print("  - Use :raw for immediate text injection")

    def _cleanup(self) -> None:
        """Clean up resources."""
        print("\nCleaning up...")
        self.running = False

        if self.output_thread and self.output_thread.is_alive():
            print("Waiting for output monitor to stop...")
            self.output_thread.join(timeout=2.0)

        if self.session.is_alive():
            print("Stopping TUI session...")
            self.session.stop()

        print("Cleanup complete")


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Demo script for TUI Session with Claude Code",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                           # Launch Claude Code
  %(prog)s --command "python -i"     # Launch Python REPL instead
  %(prog)s --size 100x30             # Use custom terminal size
  %(prog)s --command "bash"          # Launch bash shell
        """
    )

    parser.add_argument(
        "--command",
        default="claude-code",
        help="Command to execute (default: claude-code)"
    )

    parser.add_argument(
        "--size",
        default="120x32",
        help="Terminal size as WIDTHxHEIGHT (default: 120x32)"
    )

    parser.add_argument(
        "--cwd",
        help="Working directory for the command"
    )

    parser.add_argument(
        "--paste-mode",
        choices=["raw", "bracketed", "auto"],
        default="raw",
        help="Paste mode for large text (default: raw)"
    )

    return parser.parse_args()


def main() -> NoReturn:
    """Main entry point for the demo."""
    print("TUI Session Demo - Claude Code PTY Controller")
    print("=" * 60)

    args = parse_args()

    # Parse terminal size
    try:
        if 'x' not in args.size:
            raise ValueError("Invalid size format")
        width_str, height_str = args.size.split('x', 1)
        cols = int(width_str)
        rows = int(height_str)
    except ValueError:
        print("Invalid terminal size format. Use: WIDTHxHEIGHT (e.g., 120x32)")
        sys.exit(1)

    # Parse command
    if isinstance(args.command, str):
        command_list = args.command.split()
    else:
        command_list = [args.command]

    # Create configuration
    config = TuiSessionConfig(
        command=command_list,
        cols=cols,
        rows=rows,
        cwd=args.cwd,
        paste_mode=args.paste_mode,
    )

    # Validate configuration
    try:
        config.__post_init__()
    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    # Run the demo
    demo = InteractiveTuiDemo(config)

    try:
        demo.start()
    except Exception as e:
        print(f"Demo failed: {e}")
        sys.exit(1)

    print("Demo finished!")
    sys.exit(0)


if __name__ == "__main__":
    main()