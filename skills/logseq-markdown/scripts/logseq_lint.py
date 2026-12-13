#!/usr/bin/env python3
"""Check a Logseq graph of Markdown files. Python 3.11+, standard library only. It never changes a file.

    python3 logseq_lint.py GRAPH                       check every page and journal
    python3 logseq_lint.py GRAPH --only pages/a.md     check the whole graph, report only these files
    python3 logseq_lint.py GRAPH --journal today       print the file and title of a journal page
    python3 logseq_lint.py GRAPH --page "Work/Ideas"   print the file of a page

Exit code: 0 no errors (warnings may remain), 1 errors, 2 wrong use or a file that cannot be read.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote, unquote

MARKERS = {"NOW", "LATER", "TODO", "DOING", "DONE", "WAITING", "WAIT", "CANCELED", "CANCELLED", "IN-PROGRESS"}
WRONG_MARKERS = {
    "IN PROGRESS": "IN-PROGRESS", "IN_PROGRESS": "IN-PROGRESS", "INPROGRESS": "IN-PROGRESS", "WIP": "DOING", "NEXT": "NOW",
    "CANCEL": "CANCELLED", "COMPLETE": "DONE", "COMPLETED": "DONE", "FINISHED": "DONE", "BLOCKED": "WAITING",
}  # fmt: skip
OPERATORS = {"and", "or", "not", "between", "property", "task", "todo", "priority", "page", "page-property", "page-tags"}
OPERATORS |= {"all-page-tags", "sort-by", "sample", "namespace"}
BUILT_IN = {"id", "title", "alias", "tags", "icon", "public", "template", "template-including-parent", "collapsed", "filters"}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("January", "February", "March", "April", "May", "June", "July")
MONTHS += ("August", "September", "October", "November", "December")
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
BULLET = re.compile(r"([ \t]*)-(?:[ \t]+(.*)|$)")
PROPERTY = re.compile(r"([^\s:`\"'(\[{][^:`]{0,60}?)::(?:\s+(.*)|$)")
PROPERTY_NAME = re.compile(r"(?![\d])(?![-+.]\d)[\w.*+!?$%&=<>-]+")
TIMESTAMP = re.compile(r"<(\d{4}-\d{2}-\d{2})(?: ([^\s\d<>]+))?(?: ([01]?\d|2[0-3]):([0-5]\d))?(?: (?:\+|\+\+|\.\+)\d+[hdwmy])?>")
INLINE_CODE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
EDN = re.compile(r'[\s,]+|;[^\n]*|#"(?:\\.|[^"\\])*"|"(?:\\.|[^"\\])*"|#_|#\{|#\(|[(){}\[\]]|\\\S\w*|[^\s,;"(){}\[\]]+|"')
CLOSES = {"(": ")", "#(": ")", "[": "]", "{": "}", "#{": "}"}


class Name(str):
    """A keyword, symbol or number in EDN, to tell it from a string."""


class EdnError(ValueError):
    pass


def read_edn(text: str):
    """Read one EDN value. Maps become dicts, all other collections become lists."""
    stack: list[tuple[str, list]] = [("", [])]
    for match in EDN.finditer(text):
        token = match[0]
        if token.isspace() or token[0] in ",;":
            continue
        if token == '"':
            raise EdnError("a string is not closed")
        if token in CLOSES:
            stack.append((token, []))
            continue
        if token in ")]}":
            opened, items = stack.pop()
            if not opened:
                raise EdnError(f"there is a `{token}` too many")
            if CLOSES[opened] != token:
                raise EdnError(f"`{opened}` is closed with `{token}`")
            value = _without_discarded(items)
            if opened == "{":
                if len(value) % 2:
                    raise EdnError("a map has a key without a value")
                value = {key: item for key, item in zip(value[::2], value[1::2], strict=True) if isinstance(key, str)}
            stack[-1][1].append(value)
        elif token[0] == '"':
            stack[-1][1].append(re.sub(r'\\(["\\])', r"\1", token[1:-1]))
        else:
            stack[-1][1].append(Name(token))
    if len(stack) > 1:
        raise EdnError(f"`{stack[-1][0]}` is not closed")
    items = _without_discarded(stack[0][1])
    if len(items) != 1:
        raise EdnError(f"expected one value, found {len(items)}")
    return items[0]


def _without_discarded(items: list) -> list:
    """Apply `#_`, which drops the value after it."""
    kept, skip = [], 0
    for item in items:
        if isinstance(item, Name) and item == "#_":
            skip += 1
        elif skip:
            skip -= 1
        else:
            kept.append(item)
    return kept


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    level: str
    rule: str
    message: str


class GraphError(Exception):
    """The folder or its config cannot be used."""


@dataclass
class Config:
    pages: str = "pages"
    journals: str = "journals"
    journal_file: str = "yyyy_MM_dd"
    journal_title: str = "MMM do, yyyy"
    name_format: str = ":legacy"  # what Logseq uses when the key is missing
    hidden: tuple[str, ...] = ()


def read_config(root: Path) -> Config:
    path = root / "logseq" / "config.edn"
    if not path.is_file():
        raise GraphError(f"{root} is not a Logseq file graph: logseq/config.edn is missing")
    try:
        data = read_edn(path.read_text("utf-8-sig"))
    except (OSError, ValueError) as error:
        raise GraphError(f"cannot read logseq/config.edn: {error}") from None
    if not isinstance(data, dict):
        raise GraphError("cannot read logseq/config.edn: it is not a map")

    def text(key: str, default: str) -> str:
        value = data.get(key)
        return value if isinstance(value, str) and value else default

    hidden = data.get(":hidden")
    return Config(
        text(":pages-directory", "pages").strip("/"),
        text(":journals-directory", "journals").strip("/"),
        text(":journal/file-name-format", "yyyy_MM_dd"),
        text(":journal/page-title-format", "MMM do, yyyy"),
        text(":file/name-format", ":legacy"),
        tuple(item.strip("/") for item in hidden if isinstance(item, str) and item.strip("/")) if isinstance(hidden, list) else (),
    )


# Dates and file names


def _date_parts(pattern: str) -> list[str]:
    """Split a date format into its fields and the text between them. An unknown field gives an empty list."""
    known = {"yyyy", "yy", "MMMM", "MMM", "MM", "M", "dd", "d", "do", "EEEE", "EEE"}
    parts = [match[0] for match in re.finditer(r"do|([A-Za-z])\1*|[^A-Za-z]+", pattern)]
    return parts if all(part in known or not part[0].isascii() or not part[0].isalpha() for part in parts) else []


def format_date(day: dt.date, pattern: str) -> str | None:
    suffix = "th" if 10 < day.day < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day.day % 10, "th")
    month, week = MONTHS[day.month - 1], DAY_NAMES[day.weekday()]
    values = {
        "yyyy": f"{day.year:04}", "yy": f"{day.year % 100:02}", "MMMM": month, "MMM": month[:3], "MM": f"{day.month:02}",
        "M": str(day.month), "dd": f"{day.day:02}", "d": str(day.day), "do": f"{day.day}{suffix}", "EEEE": week, "EEE": week[:3],
    }  # fmt: skip
    parts = _date_parts(pattern)
    return "".join(values.get(part, part) for part in parts) if parts else None


def is_journal_name(name: str, pattern: str) -> bool | None:
    """None when this tool does not know the format."""
    parts = _date_parts(pattern)
    fields = {"yyyy": r"(?P<y>\d{4})", "MM": r"(?P<m>\d\d)", "M": r"(?P<m>\d\d?)", "dd": r"(?P<d>\d\d)", "d": r"(?P<d>\d\d?)"}
    if not parts or not any(part in fields for part in parts) or any(part.isalpha() and part.isascii() and part not in fields for part in parts):
        return None
    if len({part[0] for part in parts if part in fields}) < 3 or sum(part in fields for part in parts) != 3:
        return None
    match = re.fullmatch("".join(fields.get(part) or re.escape(part) for part in parts), name)
    try:
        return bool(match and dt.date(int(match["y"]), int(match["m"]), int(match["d"])))
    except ValueError:
        return False


def page_file_name(title: str) -> str:
    """The file name that the :triple-lowbar format gives a page title."""
    name = re.sub(r"%(?=[0-9a-fA-F]{2})", "%25", title)
    name = re.sub(r'[:*?"<>|#\\]+', lambda match: quote(match[0], safe=""), name)
    name = re.sub(r"^\.", "%2E", name)
    if name.endswith(".") or re.fullmatch(r"CON|PRN|AUX|NUL|(COM|LPT)[1-9]", name):
        name += "/"
    for text in ("___", "_/", "/_"):
        name = name.replace(text, text.replace("_", "%5F"))
    return name.replace("/", "___") + ".md"


# The checks


class Linter:
    def __init__(self, root: Path, config: Config):
        self.root, self.config = root, config
        self.findings: list[Finding] = []
        self.ids: dict[str, tuple[str, int]] = {}
        self.refs: list[tuple[str, int, str]] = []
        self.pages: dict[str, str] = {}

    def add(self, file: str, line: int, level: str, rule: str, message: str) -> None:
        self.findings.append(Finding(file, line, level, rule, message))

    def files(self) -> list[str]:
        found = []
        for folder, dirs, names in os.walk(self.root):
            here = Path(folder)
            top = here == self.root
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "node_modules" and not (top and d in ("logseq", "assets")))
            for name in sorted(names):
                path = here / name
                relative = path.relative_to(self.root).as_posix()
                hidden = any(relative == item or relative.startswith(item + "/") for item in self.config.hidden)
                if name.endswith(".md") and not path.is_symlink() and not hidden:
                    found.append(relative)
        return found

    def run(self) -> list[Finding]:
        for file in self.files():
            try:
                text = (self.root / file).read_text("utf-8-sig")
            except (OSError, UnicodeDecodeError) as error:
                raise GraphError(f"cannot read {file}: {error}") from None
            title = self.check_text(file, text)
            self.check_name(file, title)
        for file, line, uuid in self.refs:
            if uuid not in self.ids:
                self.add(file, line, "error", "dangling-ref", f"no block in this graph has `id:: {uuid}`")
        return sorted(set(self.findings), key=lambda f: (f.file, f.line, f.rule, f.message))

    def check_name(self, file: str, title: str | None) -> None:
        path = Path(file)
        name, folder = path.stem, path.parent.as_posix()
        if folder == self.config.journals:
            if is_journal_name(name, self.config.journal_file) is False:
                self.add(file, 0, "error", "journal-name", f"the name does not fit the journal format `{self.config.journal_file}`")
            return
        if folder == self.config.pages and self.config.name_format == ":triple-lowbar" and not title:
            if "%2f" in name.lower():
                right = page_file_name(unquote(name))
                self.add(file, 0, "warning", "namespace-name", f"this graph writes `/` as `___`, so the name should be `{right}`")
            elif re.search(r'[:*?"<>|#\\]', name):
                self.add(file, 0, "error", "page-name", f"the name has a reserved character; it should be `{page_file_name(name)}`")
        page = (title or unquote(name.replace("___", "/"))).casefold()
        if page in self.pages:
            self.add(file, 0, "error", "duplicate-page", f"{self.pages[page]} is the same page; names ignore upper and lower case")
        else:
            self.pages[page] = file

    def check_text(self, file: str, text: str) -> str | None:
        """Check one file and return the value of its `title::` page property."""
        lines = text.split("\n")
        title = None
        level = -1  # indentation of the current block; -1 before the first one
        heading = in_properties = False
        styles: set[str] = set()
        fence: tuple[str, int, list[str]] | None = None
        start = 0
        if lines[0].strip() == "---" and "---" in (line.strip() for line in lines[1:60]):
            start = [line.strip() for line in lines].index("---", 1) + 1
            named = [re.match(r"title:\s*(\S.*)", line.strip()) for line in lines[1:start]]
            title = next((match[1].strip("'\" ") for match in named if match), None)
            self.add(file, 1, "warning", "yaml", "YAML at the top; early Logseq versions wrote this, but new pages use `key:: value` lines")
        for number, raw in enumerate(lines[start:], start + 1):
            line = raw.rstrip()
            bullet = BULLET.match(line) if fence is None else None
            body = (bullet[2] or "") if bullet else line.strip()
            if fence:
                closing = body.upper() if fence[0].startswith("#+END_") else body
                if closing == fence[0] or (fence[0] == "$$" and "$$" in body) or (fence[0] == "```" and re.fullmatch("`{3,}", body)):
                    if fence[0] == "#+END_QUERY":
                        self.check_query(file, fence[1], "\n".join(fence[2]))
                    fence = None
                else:
                    fence[2].append(line)
                continue
            if not line.strip():
                continue
            if bullet:
                level, heading = self.check_indent(file, number, bullet[1], level, styles), False
                in_properties = True
            elif re.match(r"#{1,6}\s", line):
                level, heading, in_properties = 0, True, True
                body = re.sub(r"^#+\s+", "", body)
            elif level < 0 and not PROPERTY.fullmatch(body):
                self.add(file, number, "error", "outside-block", "this line is not in a block; start it with `- `")
                level = 0
            elif level >= 0 and not heading and not line[0].isspace():
                self.add(file, number, "error", "outside-block", "this line leaves its block; indent it by two spaces more than the `-`")
            opening = re.match(r"(`{3,})|#\+BEGIN_(\w+)", body, re.I)
            if opening and not (opening[1] and "`" in body[len(opening[1]) :]):
                fence = ("```" if opening[1] else f"#+END_{opening[2].upper()}", number, [])
                continue
            if body.startswith("$$") and body.count("$$") % 2:
                fence = ("$$", number, [])
                continue
            found = self.check_property(file, number, body, bullet is not None, in_properties)
            if found and found[0] == "title" and level < 0:
                title = found[1]
            in_properties = bool(found) or bullet is not None or heading
            if not found or found[0] not in ("id", "title", "query-properties"):
                self.check_line(file, number, body, bullet is not None)
        if fence:
            self.add(file, fence[1], "error", "unclosed", f"this part is never closed; '{fence[0]}' is missing")
        return title

    def check_indent(self, file: str, number: int, indent: str, level: int, styles: set[str]) -> int:
        tabs = "\t" in indent
        if indent:
            styles.add("tabs" if tabs else "spaces")
            if "told" not in styles and ((tabs and " " in indent) or len(styles) > 1):
                self.add(file, number, "warning", "mixed-indent", "tabs and spaces are mixed; Logseq indents blocks with tabs")
                styles.add("told")
        new = indent.count("\t") if tabs or not indent else level + 1 if level >= 0 and len(indent) > level * 2 else len(indent) // 2
        if tabs and new > level + 1:
            self.add(
                file, number, "error", "indent-jump", f"this block is {new - max(level, 0)} levels deeper than the one above; go one level at a time"
            )
        return new

    def check_property(self, file: str, number: int, body: str, first: bool, position: bool) -> tuple[str, str] | None:
        match = PROPERTY.fullmatch(body)
        if match:
            name, value = match[1], (match[2] or "").strip()
            if not PROPERTY_NAME.fullmatch(name):
                if position and not first:
                    self.add(file, number, "error", "property-name", f"`{name}` is not a valid property name; use letters, digits and `-`")
                return None
            if name.lower() == "id":
                if not re.fullmatch(UUID, value):
                    self.add(
                        file,
                        number,
                        "error",
                        "bad-id",
                        "an `id::` must be a UUID, like the output of `python3 -c 'import uuid; print(uuid.uuid4())'`",
                    )
                elif value.lower() in self.ids:
                    self.add(file, number, "error", "duplicate-id", "the same `id::` is at {}:{}".format(*self.ids[value.lower()]))
                else:
                    self.ids[value.lower()] = (file, number)
            return name.lower(), value
        if position and not first and (wrong := re.match(r"([\w-]+)(::?)(?=\s|\S)", body)) and wrong[1].lower() in BUILT_IN:
            self.add(file, number, "warning", "property-syntax", f"write `{wrong[1]}:: value`, with two colons and a space")
        return None

    def check_line(self, file: str, number: int, body: str, first: bool) -> None:
        def warn(rule: str, message: str) -> None:
            self.add(file, number, "warning", rule, message)

        if timed := re.match(r"(SCHEDULED|DEADLINE):\s*(.*)", body):
            self.check_timestamp(file, number, timed[1], timed[2])
            return
        if first:
            if re.match(r"\[[ xX]\]\s", body):
                warn("checkbox", "a checkbox is not a Logseq task, so task queries do not find it; write `TODO` or `DONE`")
            for wrong, right in WRONG_MARKERS.items():
                if re.match(rf"{wrong}\s(?=\S)", body):
                    warn("task-marker", f"`{wrong}` is not a Logseq task marker; did you mean `{right}`?")
            task = re.match(r"([A-Z-]+)\s+\[#([^\]]*)\]", body)
            if task and task[1] in MARKERS and task[2] not in ("A", "B", "C"):
                warn("priority", f"`[#{task[2]}]` is not a priority; use `[#A]`, `[#B]` or `[#C]`")
        text = re.sub(r"\$\$.*?\$\$|\$[^$\s][^$]*\$", "", INLINE_CODE.sub("", body))  # no code, no formulas
        if re.match(r">\s*\[!\w+\]", text):
            warn("obsidian-callout", "this is an Obsidian callout; use `#+BEGIN_NOTE` and `#+END_NOTE`")
        if re.search(r"!\[\[[^\]]+\]\]", text):
            warn("obsidian-embed", "this is an Obsidian embed; use `{{embed [[page]]}}`, or `![](../assets/file.png)` for a file")
        if re.search(r"(?<!!)\[\[[^\[\]|]+\|[^\[\]]+\]\]", text):
            warn("obsidian-alias", "this is an Obsidian link text; use `[text]([[page]])`")
        for ref in re.finditer(rf"\(\(\s*({UUID})\s*\)\)", text):
            self.refs.append((file, number, ref[1].lower()))
        for opened, closed, example in (("[[", "]]", "[[page]]"), ("{{", "}}", "{{query ...}}")):
            if "[:" not in text and text.count(opened) != text.count(closed):  # [: starts inline Hiccup
                self.add(file, number, "error", "brackets", f"`{opened}` and `{closed}` do not match up, as in `{example}`")
        for query in re.finditer(r"(?<!\{)\{\{query\s+(.{0,2000}?)\}\}", text):
            try:
                read_edn(f"({query[1]})")
            except EdnError as error:
                self.add(file, number, "error", "query", f"broken simple query: {error}")
                continue
            plain = re.sub(r'\[\[.*?\]\]|"[^"]*"', "", query[1])
            for name in re.findall(r"\(\s*([A-Za-z][\w-]*)", plain):
                if name.lower() not in OPERATORS:
                    warn("query-operator", f"`{name}` is not a filter of simple queries, so Logseq ignores it")

    def check_timestamp(self, file: str, number: int, kind: str, value: str) -> None:
        match = TIMESTAMP.fullmatch(value.strip())
        try:
            day = dt.date.fromisoformat(match[1]) if match else None
        except ValueError:
            day = None
        if not match or not day:
            self.add(file, number, "error", "timestamp", f"write `{kind}: <2026-12-15 Tue>`, with a real date")
        elif match[2] in DAYS and match[2] != DAYS[day.weekday()]:
            self.add(file, number, "warning", "weekday", f"{match[1]} is a {DAYS[day.weekday()]}, not a {match[2]}")

    def check_query(self, file: str, number: int, text: str) -> None:
        try:
            query = read_edn(text)
        except EdnError as error:
            self.add(file, number, "error", "query", f"broken advanced query: {error}")
            return
        if not isinstance(query, dict) or ":query" not in query:
            self.add(file, number, "error", "query", "an advanced query is a map with a `:query` key, like `{:query [...]}`")
            return
        body, inputs = query[":query"], query.get(":inputs", [])
        if isinstance(body, list) and body and body[0] == ":find" and isinstance(inputs, list):
            if ":where" not in body:
                self.add(file, number, "error", "query", "the query has no `:where`")
            names = []
            if ":in" in body:
                for item in body[body.index(":in") + 1 :]:
                    if isinstance(item, Name) and item.startswith(":"):
                        break
                    if item not in ("$", "%"):
                        names.append(item)
            rules = int("%" in body)  # with `%` in `:in`, the rules may be the last input
            if len(inputs) - len(names) not in (0, rules):
                self.add(file, number, "error", "query", f"`:in` names {len(names)} inputs after `$`, but `:inputs` has {len(inputs)}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Check a Logseq graph of Markdown files. It never changes a file.")
    parser.add_argument("graph", type=Path, help="the folder that holds logseq/config.edn")
    parser.add_argument("--only", nargs="+", metavar="FILE", help="read the whole graph, but report only these files (paths inside the graph)")
    parser.add_argument("--strict", action="store_true", help="warnings also give exit code 1")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--journal", metavar="DATE", help="print the file and the title of a journal page: today or 2026-12-13")
    parser.add_argument("--page", metavar="TITLE", help="print the file of a page")
    args = parser.parse_args(argv)
    try:
        config = read_config(args.graph)
        if args.journal or args.page:
            return _paths(args, config)
        linter = Linter(args.graph, config)
        found = linter.run()
        if args.only:
            wanted = {Path(name).as_posix() for name in args.only}
            if missing := sorted(wanted - set(linter.files())):
                raise GraphError(f"not a page of this graph: {', '.join(missing)}")
            found = [item for item in found if item.file in wanted]
    except GraphError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    errors = sum(item.level == "error" for item in found)
    if args.json:
        print(
            json.dumps(
                {"errors": errors, "warnings": len(found) - errors, "findings": [asdict(item) for item in found]}, indent=2, ensure_ascii=False
            )
        )
    else:
        for item in found:
            print(f"{item.file}:{item.line or 1}: {item.level} [{item.rule}] {item.message}")
        print(f"{errors} errors, {len(found) - errors} warnings")
    return 1 if errors or (args.strict and found) else 0


def _paths(args: argparse.Namespace, config: Config) -> int:
    if args.page:
        if config.name_format != ":triple-lowbar" and re.search(r'[/:*?"<>|#\\%]', args.page):
            raise GraphError("this graph uses the old file name format; create this page in Logseq instead")
        print(f"{config.pages}/{page_file_name(args.page)}")
        return 0
    try:
        day = dt.date.today() if args.journal == "today" else dt.date.fromisoformat(args.journal)
    except ValueError:
        raise GraphError(f"{args.journal} is not a date; write it like 2026-12-13") from None
    name, title = format_date(day, config.journal_file), format_date(day, config.journal_title)
    if not name or "/" in name:
        raise GraphError(f"this tool does not know the journal format `{config.journal_file}`; look at the names in {config.journals}/")
    print(f"file: {config.journals}/{name}.md\ntitle: {title or f'unknown format {config.journal_title}'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
