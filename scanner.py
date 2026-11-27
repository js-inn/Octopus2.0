# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jujita Stairs
# Licensed under the Apache License, Version 2.0 (see LICENSE file).

#!/usr/bin/env python3
"""
Local folder scanner for EU contract PDFs staged from Proton Drive.
Note: Proton Drive cannot be queried directly from Termux; stage downloaded
PDFs into a local directory first.
"""

import os
import re
import sys
from pathlib import Path
from pypdf import PdfReader


def load_folder_pdfs(folder: Path) -> dict[str, list[tuple[int, str]]]:
    """Load text per page for every PDF in the given folder."""
    corpus: dict[str, list[tuple[int, str]]] = {}
    if not folder.exists() or not folder.is_dir():
        return corpus

    pdf_files = sorted(
        [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"],
        key=lambda p: p.name.lower(),
    )

    for pdf_path in pdf_files:
        pages: list[tuple[int, str]] = []
        try:
            reader = PdfReader(str(pdf_path))
            for idx, page in enumerate(reader.pages, start=1):
                txt = page.extract_text() or ""
                pages.append((idx, txt))
            corpus[pdf_path.name] = pages
        except Exception as exc:
            print(f"[WARN] Could not read {pdf_path.name}: {exc}")

    return corpus


def search_keyword(corpus: dict[str, list[tuple[int, str]]], query: str) -> None:
    pattern = re.compile(re.escape(query), re.IGNORECASE)
    matches = 0

    print(f"\n=== Folder Search: '{query}' ===")
    for filename, pages in corpus.items():
        for page_num, text in pages:
            for line in text.splitlines():
                if pattern.search(line):
                    matches += 1
                    clean = " ".join(line.split())
                    print(f"[{filename} | p.{page_num}] {clean[:180]}")

    if matches == 0:
        print("No matches found (if a PDF is scanned/image-only, text extraction may be empty).")
    else:
        print(f"Total matching lines: {matches}")


def extract_article(corpus: dict[str, list[tuple[int, str]]], article_ref: str) -> None:
    target = re.escape(article_ref.strip())
    header_re = re.compile(rf"\b(?:article|art\.?)\s+{target}\b", re.IGNORECASE)

    print(f"\n=== Article Lookup: '{article_ref}' ===")
    found = False
    for filename, pages in corpus.items():
        for page_num, text in pages:
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if header_re.search(line):
                    found = True
                    snippet = "\n".join(lines[i : min(i + 25, len(lines))])
                    print(f"--- {filename} (Page {page_num}) ---")
                    print(snippet)
                    print("-" * 50)

    if not found:
        print(f"No section header matching '{article_ref}' found.")


def print_summary(folder: Path, corpus: dict[str, list[tuple[int, str]]]) -> None:
    print(f"Folder: {folder}")
    print(f"PDFs loaded: {len(corpus)}")
    for fname, pages in corpus.items():
        non_empty = sum(1 for _, t in pages if t.strip())
        print(f"  - {fname}: {len(pages)} pages ({non_empty} with extractable text)")
    print("\nCommands:")
    print("  art <number>   -> Search article headings across folder PDFs (e.g., art II.20.3)")
    print("  find <words>   -> Search keyword/phrase across folder PDFs (e.g., find EEA)")
    print("  reload         -> Re-scan folder after moving new PDFs from Downloads")
    print("  exit           -> Quit\n")


def main() -> None:
    folder_arg = sys.argv[1] if len(sys.argv) > 1 else "."
    folder = Path(folder_arg).expanduser().resolve()

    if not folder.exists():
        print(f"Folder does not exist: {folder}")
        print("Download PDFs from Proton Drive first, then move them into the folder.")
        sys.exit(1)

    corpus = load_folder_pdfs(folder)
    print_summary(folder, corpus)

    while True:
        try:
            raw = input("eu-folder> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            continue
        if raw.lower() == "exit":
            break
        if raw.lower() == "reload":
            corpus = load_folder_pdfs(folder)
            print_summary(folder, corpus)
            continue
        if raw.lower().startswith("find "):
            search_keyword(corpus, raw[5:].strip())
        elif raw.lower().startswith("art "):
            extract_article(corpus, raw[4:].strip())
        else:
            print("Unknown command. Use: art <number>, find <words>, reload, or exit")


if __name__ == "__main__":
    main()
