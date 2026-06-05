#!/usr/bin/env python3
"""A tiny keyboard-driven terminal directory browser."""

from __future__ import annotations

import atexit
import math
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


CSI = "\x1b["
RESET = CSI + "0m"
BOLD = CSI + "1m"
DIM = CSI + "2m"
REVERSE = CSI + "7m"
BLUE = CSI + "34m"
CYAN = CSI + "36m"
YELLOW = CSI + "33m"
RED = CSI + "31m"
WINDOWS_INPUT_HANDLE = None
WINDOWS_ORIGINAL_INPUT_MODE = None


@dataclass(frozen=True)
class Entry:
    name: str
    path: Path
    is_dir: bool


def enable_ansi_on_windows() -> None:
    if os.name != "nt":
        return

    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def configure_input_on_windows() -> None:
    global WINDOWS_INPUT_HANDLE, WINDOWS_ORIGINAL_INPUT_MODE

    if os.name != "nt":
        return

    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return

        WINDOWS_INPUT_HANDLE = handle
        WINDOWS_ORIGINAL_INPUT_MODE = mode.value
        raw_mode = mode.value
        raw_mode &= ~0x0001  # ENABLE_PROCESSED_INPUT; lets Ctrl+C arrive as a key.
        raw_mode &= ~0x0002  # ENABLE_LINE_INPUT
        raw_mode &= ~0x0004  # ENABLE_ECHO_INPUT
        kernel32.SetConsoleMode(handle, raw_mode)
    except Exception:
        WINDOWS_INPUT_HANDLE = None
        WINDOWS_ORIGINAL_INPUT_MODE = None


def restore_input_on_windows() -> None:
    if os.name != "nt" or WINDOWS_INPUT_HANDLE is None or WINDOWS_ORIGINAL_INPUT_MODE is None:
        return

    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleMode(WINDOWS_INPUT_HANDLE, WINDOWS_ORIGINAL_INPUT_MODE)
    except Exception:
        pass


def write(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


def truncate(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:width]
    return text[: width - 3] + "..."


def printable_path(path: Path, width: int) -> str:
    return truncate(str(path), max(8, width))


def read_entries(directory: Path) -> tuple[list[Entry], str]:
    try:
        raw_entries = list(directory.iterdir())
    except PermissionError:
        return [], "Permission denied."
    except FileNotFoundError:
        return [], "Directory no longer exists."
    except OSError as exc:
        return [], str(exc)

    entries: list[Entry] = []
    for path in raw_entries:
        try:
            is_dir = path.is_dir()
        except OSError:
            is_dir = False
        entries.append(Entry(path.name, path, is_dir))

    entries.sort(key=lambda entry: (not entry.is_dir, entry.name.lower()))
    return entries, ""


def terminal_size() -> tuple[int, int]:
    size = shutil.get_terminal_size((100, 30))
    return max(size.columns, 40), max(size.lines, 12)


def cell_text(entry: Entry, width: int, selected: bool) -> str:
    suffix = "/" if entry.is_dir else ""
    prefix = "> " if entry.is_dir else "  "
    label = truncate(prefix + entry.name + suffix, width - 1)
    label = label.ljust(width)

    color = CYAN if entry.is_dir else RESET
    if entry.name.startswith("."):
        color += DIM

    if selected:
        return f"{REVERSE}{BOLD}{label}{RESET}"
    return f"{color}{label}{RESET}"


def clamp_selected(selected: int, count: int) -> int:
    if count == 0:
        return 0
    return max(0, min(selected, count - 1))


def layout(entries: list[Entry], width: int, height: int, selected: int) -> tuple[int, int, int, int]:
    max_name = max((len(entry.name) + 4 for entry in entries), default=18)
    cell_width = max(18, min(max_name + 2, max(18, width // 2)))
    columns = max(1, width // cell_width)
    rows = max(1, math.ceil(len(entries) / columns))
    available_rows = max(1, height - 6)
    selected_row = selected // columns
    first_row = min(max(0, selected_row - available_rows + 1), max(0, rows - available_rows))
    return cell_width, columns, available_rows, first_row


def render(directory: Path, entries: list[Entry], selected: int, status: str) -> None:
    width, height = terminal_size()
    selected = clamp_selected(selected, len(entries))
    cell_width, columns, available_rows, first_row = layout(entries, width, height, selected)
    rows = max(1, math.ceil(len(entries) / columns))
    last_row = min(rows, first_row + available_rows)

    write(CSI + "H" + CSI + "2J")
    write(f"{BOLD}trav{RESET}  {printable_path(directory, width - 8)}\n")
    write(f"{DIM}Arrows/WASD move  Enter open  Space parent  q/Esc/Ctrl+C exit{RESET}\n\n")

    if not entries:
        write(f"{YELLOW}(empty directory){RESET}\n")
    else:
        for row in range(first_row, last_row):
            line_parts: list[str] = []
            for column in range(columns):
                index = row * columns + column
                if index >= len(entries):
                    break
                line_parts.append(cell_text(entries[index], cell_width, index == selected))
            write("".join(line_parts).rstrip() + "\n")

    remaining_lines = height - (4 + max(1, last_row - first_row)) - 1
    if remaining_lines > 0:
        write("\n" * remaining_lines)

    position = f"{selected + 1}/{len(entries)}" if entries else "0/0"
    more = ""
    if first_row > 0:
        more += "above "
    if last_row < rows:
        more += "below"
    more = more.strip()
    footer = status or (f"Items {position}" + (f" - more {more}" if more else ""))
    footer_color = RED if status else DIM
    write(f"{footer_color}{truncate(footer, width)}{RESET}")


def read_key() -> str:
    if os.name == "nt":
        return read_key_windows()
    return read_key_posix()


def read_key_windows() -> str:
    try:
        return read_key_windows_console()
    except OSError:
        return read_key_windows_msvcrt()


def read_key_windows_console() -> str:
    import ctypes
    from ctypes import wintypes

    key_event = 0x0001
    std_input_handle = -10
    vk_return = 0x0D
    vk_escape = 0x1B
    vk_space = 0x20
    vk_left = 0x25
    vk_up = 0x26
    vk_right = 0x27
    vk_down = 0x28

    class CharUnion(ctypes.Union):
        _fields_ = [
            ("UnicodeChar", wintypes.WCHAR),
            ("AsciiChar", ctypes.c_char),
        ]

    class KeyEventRecord(ctypes.Structure):
        _fields_ = [
            ("bKeyDown", wintypes.BOOL),
            ("wRepeatCount", wintypes.WORD),
            ("wVirtualKeyCode", wintypes.WORD),
            ("wVirtualScanCode", wintypes.WORD),
            ("uChar", CharUnion),
            ("dwControlKeyState", wintypes.DWORD),
        ]

    class EventUnion(ctypes.Union):
        _fields_ = [("KeyEvent", KeyEventRecord)]

    class InputRecord(ctypes.Structure):
        _fields_ = [
            ("EventType", wintypes.WORD),
            ("Event", EventUnion),
        ]

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(std_input_handle)
    record = InputRecord()
    read = wintypes.DWORD()

    while True:
        if not kernel32.ReadConsoleInputW(handle, ctypes.byref(record), 1, ctypes.byref(read)):
            raise OSError("ReadConsoleInputW failed")
        if record.EventType != key_event:
            continue

        event = record.Event.KeyEvent
        if not event.bKeyDown:
            continue

        key_code = event.wVirtualKeyCode
        if key_code == vk_space:
            return "parent"
        if key_code == vk_left:
            return "left"
        if key_code == vk_right:
            return "right"
        if key_code == vk_up:
            return "row_up"
        if key_code == vk_down:
            return "row_down"
        if key_code == vk_return:
            return "open"
        if key_code == vk_escape:
            return "quit"

        char = event.uChar.UnicodeChar
        if char == "\x03":
            raise KeyboardInterrupt
        if char.lower() == "q":
            return "quit"
        if char.lower() in {"a", "d", "w", "s"}:
            return {
                "a": "left",
                "d": "right",
                "w": "row_up",
                "s": "row_down",
            }[char.lower()]


def read_key_windows_msvcrt() -> str:
    import msvcrt

    char = msvcrt.getwch()
    if char in ("\x00", "\xe0"):
        code = msvcrt.getwch()
        return {
            "K": "left",
            "M": "right",
            "H": "row_up",
            "P": "row_down",
        }.get(code, "unknown")
    if char in ("\r", "\n"):
        return "open"
    if char == " ":
        return "parent"
    if char == "\x1b":
        return "quit"
    if char == "\x03":
        raise KeyboardInterrupt
    if char.lower() == "q":
        return "quit"
    if char.lower() in {"a", "d", "w", "s"}:
        return {
            "a": "left",
            "d": "right",
            "w": "row_up",
            "s": "row_down",
        }[char.lower()]
    return "unknown"


def read_key_posix() -> str:
    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        char = sys.stdin.read(1)
        if char == "\x1b" and select.select([sys.stdin], [], [], 0.05)[0]:
            sequence = char + sys.stdin.read(2)
            return {
                "\x1b[D": "left",
                "\x1b[C": "right",
                "\x1b[A": "row_up",
                "\x1b[B": "row_down",
            }.get(sequence, "unknown")
        if char in ("\r", "\n"):
            return "open"
        if char == " ":
            return "parent"
        if char == "\x1b":
            return "quit"
        if char == "\x03":
            raise KeyboardInterrupt
        if char.lower() == "q":
            return "quit"
        if char.lower() in {"a", "d", "w", "s"}:
            return {
                "a": "left",
                "d": "right",
                "w": "row_up",
                "s": "row_down",
            }[char.lower()]
        return "unknown"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def enter_alt_screen() -> None:
    write(CSI + "?1049h" + CSI + "?25l")
    atexit.register(exit_alt_screen)


def exit_alt_screen() -> None:
    write(CSI + "?25h" + CSI + "?1049l")


def persist_cwd(cwd_file: Path | None, directory: Path) -> None:
    if cwd_file is None:
        return

    try:
        cwd_file.write_text(str(directory), encoding="utf-8")
    except OSError:
        pass


def run(start: Path, cwd_file: Path | None = None) -> int:
    enable_ansi_on_windows()
    configure_input_on_windows()
    directory = start.resolve()
    selected = 0
    status = ""
    persist_cwd(cwd_file, directory)

    enter_alt_screen()
    try:
        while True:
            entries, scan_status = read_entries(directory)
            if scan_status:
                status = scan_status
            selected = clamp_selected(selected, len(entries))
            render(directory, entries, selected, status)
            status = ""

            key = read_key()
            if key == "quit":
                return 0
            if key == "left":
                selected = (selected - 1) % len(entries) if entries else 0
            elif key == "right":
                selected = (selected + 1) % len(entries) if entries else 0
            elif key in {"row_up", "row_down"}:
                if entries:
                    width, height = terminal_size()
                    _, columns, _, _ = layout(entries, width, height, selected)
                    step = -columns if key == "row_up" else columns
                    selected = clamp_selected(selected + step, len(entries))
            elif key == "open":
                if not entries:
                    status = "Nothing to open."
                    continue
                entry = entries[selected]
                if entry.is_dir:
                    directory = entry.path.resolve()
                    persist_cwd(cwd_file, directory)
                    selected = 0
                else:
                    status = f"{entry.name} is a file. Select a directory to open."
            elif key == "parent":
                parent = directory.parent
                if parent == directory:
                    status = "Already at the filesystem root."
                    continue
                previous = directory
                directory = parent.resolve()
                parent_entries, _ = read_entries(directory)
                selected = next(
                    (index for index, entry in enumerate(parent_entries) if entry.path.resolve() == previous),
                    0,
                )
                persist_cwd(cwd_file, directory)
    except KeyboardInterrupt:
        return 130
    finally:
        persist_cwd(cwd_file, directory)
        restore_input_on_windows()


def main(argv: Iterable[str]) -> int:
    args = list(argv)
    cwd_file: Path | None = None

    if "--write-cwd" in args:
        index = args.index("--write-cwd")
        try:
            cwd_file = Path(args[index + 1])
        except IndexError:
            print("--write-cwd requires a file path", file=sys.stderr)
            return 2
        del args[index : index + 2]

    if args and args[0] in {"-h", "--help"}:
        print("Usage: trav")
        print("Browse from the current directory with arrows or WASD.")
        print("Open a highlighted directory with Enter.")
        print("Move to the parent directory with Space.")
        print("Exiting leaves your shell in the current trav directory.")
        print("Exit with q, Esc, or Ctrl+C.")
        return 0
    return run(Path.cwd(), cwd_file)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
