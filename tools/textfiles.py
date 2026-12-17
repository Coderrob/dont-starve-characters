"""Reading and writing text files exactly, keeping their line endings (CRLF or LF)."""

from pathlib import Path


def read(path: Path) -> str:
    """Return PATH's text with its line endings as they are."""
    with path.open(encoding="utf-8", newline="") as stream:
        return stream.read()


def write(path: Path, text: str) -> None:
    """Write TEXT to PATH exactly, making its folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(text)


def newline_of(text: str) -> str:
    """Return the line ending TEXT uses: CRLF if it has any, else LF."""
    return "\r\n" if "\r\n" in text else "\n"


def with_newlines(text: str, newline: str) -> str:
    """Return TEXT with every line ending changed to NEWLINE."""
    return text.replace("\r\n", "\n").replace("\n", newline)


def subfolders(folder: Path) -> list[str]:
    """Return the names of FOLDER's subfolders, sorted (none if FOLDER doesn't exist)."""
    return sorted(path.name for path in folder.glob("*") if path.is_dir())
