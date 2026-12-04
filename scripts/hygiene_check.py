"""仓库卫生自检：禁词、脱敏与目录残留。

匹配模式由片段拼接而成，脚本自身不含任何被禁的字面串，因此可以自检自身。
命中的文件与行号会打印出来，但不会回显命中内容。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "var", ".venv", ".mypy_cache"}
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".txt",
    ".ini",
    ".toml",
    ".cfg",
    ".json",
    ".log",
    ".yaml",
    ".yml",
    ".sql",
}

BANNED_WORDS = (
    "占" + "位",
    "place" + "holder",
    "lorem" + " ipsum",
    "TO" + "DO",
    "xx" + "xx",
)

DESENSITIZE_PATTERNS = (
    ("本机回环地址", re.compile("127" + r".0.0.1")),
    ("本机主机名", re.compile("local" + "host", re.IGNORECASE)),
    ("四段数字地址", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("端口号", re.compile(r":\d{4,5}\b")),
    ("四十位提交号", re.compile(r"\b[0-9a-f]{40}\b")),
)


def iter_text_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(PROJECT_ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        files.append(path)
    return files


def scan_words(files: list[Path]) -> list[str]:
    hits: list[str] = []
    lowered = [(word.lower(), word) for word in BANNED_WORDS]
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for index, line in enumerate(text.splitlines(), start=1):
            low = line.lower()
            for needle, label in lowered:
                if needle in low:
                    hits.append(f"{path.relative_to(PROJECT_ROOT)}:{index} [{label}]")
    return hits


def scan_patterns(files: list[Path], patterns) -> list[str]:
    hits: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for index, line in enumerate(text.splitlines(), start=1):
            for label, pattern in patterns:
                if pattern.search(line):
                    hits.append(f"{path.relative_to(PROJECT_ROOT)}:{index} [{label}]")
    return hits


def scan_replacement_char(files: list[Path]) -> list[str]:
    marker = chr(0xFFFD)
    hits: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for index, line in enumerate(text.splitlines(), start=1):
            if marker in line:
                hits.append(f"{path.relative_to(PROJECT_ROOT)}:{index} [替换字符]")
    return hits


def scan_residue() -> list[str]:
    residue: list[str] = []
    for path in PROJECT_ROOT.iterdir():
        name = path.name
        if path.is_dir() and name in {"__pycache__", ".pytest_cache"}:
            residue.append(name)
        if path.is_file() and (name.startswith("_") and name.endswith(".py") or name == "err.txt"):
            residue.append(name)
    return residue


def main() -> int:
    files = iter_text_files()
    word_hits = scan_words(files)
    pattern_hits = scan_patterns(files, DESENSITIZE_PATTERNS)
    replacement_hits = scan_replacement_char(files)
    residue = scan_residue()

    print("扫描文件数            : {}".format(len(files)))
    print("禁词命中              : {}".format(len(word_hits)))
    print("脱敏命中              : {}".format(len(pattern_hits)))
    print("替换字符命中          : {}".format(len(replacement_hits)))
    print("目录残留              : {}".format(len(residue)))

    for hit in word_hits + pattern_hits + replacement_hits + residue:
        print("  - {}".format(hit))

    ok = not (word_hits or pattern_hits or replacement_hits or residue)
    print("RESULT: {}".format("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
