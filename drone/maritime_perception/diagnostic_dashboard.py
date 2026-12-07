"""Follow perception diagnostics in a terminal or print a filtered snapshot."""
import argparse
from collections import Counter, deque
import json
from pathlib import Path
import sys
import textwrap
import time

from .diagnostic_events import DiagnosticFile, EXPLANATIONS, LEVELS, RUN_FILES


def input_files(paths):
    files = {}
    for path in paths:
        candidates = (path,) if path.suffix in (".json", ".jsonl") else (path/name for name in RUN_FILES)
        for name in candidates:
            files.setdefault(name.resolve(), DiagnosticFile(name))
    return list(files.values())


def safe_text(value):
    return "".join(char if char.isprintable() else " " for char in str(value))


def matches(item, level, kinds, query):
    if LEVELS.index(item.level) < LEVELS.index(level) or (kinds and item.kind not in kinds):
        return False
    searchable = f"{item.code} {item.kind} {item.source} {item.explanation} {item.context}".casefold()
    return all(word in searchable for word in query.casefold().split())


def plain(files, args):
    while True:
        for source in files:
            for item in source.poll(final=not args.follow):
                if matches(item, args.level, args.kind, args.filter):
                    print(safe_text(f"{item.when or 'time unavailable'}  {item.level.upper()}  "
                                    f"{item.kind}/{item.code}  [{item.source}]"))
                    print(safe_text(f"  {item.explanation}"))
                    if item.context:
                        print(f"  {json.dumps(item.context, ensure_ascii=True, sort_keys=True)}")
                    sys.stdout.flush()
        if not args.follow:
            if not any(source.present for source in files):
                raise SystemExit("No diagnostic files found. Check the run path or use --follow.")
            return
        time.sleep(.25)


def interactive(screen, curses, files, args):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.timeout(250)
    history = deque(maxlen=2000)
    level, query, pinned = args.level, args.filter, None
    while True:
        for source in files:
            history.extend(source.poll())
        entries = [item for item in reversed(history) if matches(item, level, args.kind, query)]
        index = entries.index(pinned) if pinned is not None and pinned in entries else 0

        screen.erase()
        height, width = screen.getmaxyx()

        def draw(row, content, style=0):
            if 0 <= row < height and width > 1:
                try:
                    screen.addnstr(row, 0, safe_text(content), width-1, style)
                except curses.error:
                    pass  # The terminal may resize during drawing.

        seen = sum(source.present for source in files)
        draw(0, f"Maritime perception diagnostics   |   {seen} log files", curses.A_BOLD)
        counts = Counter(item.level for item in entries)
        kind = ",".join(args.kind or ["all"])
        draw(1, f"Level ≥ {level}  Kind: {kind}  Filter: {query or 'all'}   "
                f"{len(entries)} shown ({counts['error']} errors, {counts['warning']} warnings)")
        slots = max(1, height-11)
        if entries:
            start = max(0, index-slots+1)
            for i, item in enumerate(entries[start:start+slots], start):
                stamp = item.when.replace("T", " ")[11:23] if item.when[:4].isdigit() else item.when or "—"
                draw(3+i-start, f"{item.level[:4].upper():4}  {stamp:12.35}  {item.kind}/{item.code}",
                     curses.A_REVERSE if i == index else (curses.A_BOLD if item.level == "error" else 0))
            item = entries[index]
            details = [f"{item.when or 'Time unavailable'}  |  {item.source}", item.explanation]
            if item.context:
                details.append(json.dumps(item.context, ensure_ascii=True, sort_keys=True))
            line = 3+slots
            for detail in details:
                for part in textwrap.wrap(safe_text(detail), width=max(1, width-2)):
                    if line >= height-2:
                        break
                    draw(line, part)
                    line += 1
        else:
            draw(3, "No matching diagnostics yet." if seen else "Waiting for input files to appear.")
        draw(height-1, "/ filter   s severity   ↑/↓ select   PgUp/PgDn jump   End newest   q quit", curses.A_DIM)
        screen.refresh()

        key = screen.getch()
        if key in (ord("q"), 27):
            return
        if key == ord("/") and width >= 12:
            screen.move(height-1, 0)
            screen.clrtoeol()
            draw(height-1, "Filter: ")
            screen.timeout(-1)
            curses.echo()
            try:
                query = screen.getstr(height-1, 8, width-10).decode("utf-8", "replace")
            finally:
                curses.noecho()
                screen.timeout(250)
            pinned = None
        elif key == ord("s"):
            level = LEVELS[(LEVELS.index(level)+1) % len(LEVELS)]
            pinned = None
        elif key == curses.KEY_END:
            pinned = None
        elif entries and key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):
            step = {curses.KEY_UP: -1, curses.KEY_DOWN: 1, curses.KEY_PPAGE: -slots, curses.KEY_NPAGE: slots}[key]
            new = min(len(entries)-1, max(0, index+step))
            pinned = entries[new] if new else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+", help="Run directories, diagnostic JSONL files, or MAVROS pose JSON")
    parser.add_argument("--plain", action="store_true", help="Print records instead of opening the dashboard")
    parser.add_argument("--follow", action="store_true", help="Keep polling in plain mode")
    parser.add_argument("--level", choices=LEVELS, default="info", help="Minimum severity (default: info)")
    parser.add_argument("--kind", action="append", choices=sorted({kind for kind, _ in EXPLANATIONS.values()}),
                        help="Include a kind of diagnostic; repeat to include several kinds")
    parser.add_argument("--filter", default="", help="Find words in the reason, source, explanation or context")
    args = parser.parse_args()
    files = input_files(args.paths)
    try:
        if not args.plain and sys.stdin.isatty() and sys.stdout.isatty():
            try:
                import curses
                curses.wrapper(interactive, curses, files, args)
                return
            except ImportError:
                print("Terminal UI unavailable; using plain output.", file=sys.stderr)
            except curses.error:
                print("Terminal UI unavailable; using plain output.", file=sys.stderr)
        plain(files, args)
    except (BrokenPipeError, KeyboardInterrupt):
        return


if __name__ == "__main__":
    main()
