# logseq-skills — Logseq agent skills for Claude Code, Codex and other AI agents

[![CI](https://github.com/NHTanvir/logseq-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/NHTanvir/logseq-skills/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](skills/logseq-markdown/scripts/logseq_lint.py)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Five agent skills for people who keep their notes in a Logseq graph of Markdown files. They teach an agent Logseq's own syntax and come with a linter, so that the agent can check its work before you open the page.

These skills were not checked inside the Logseq app. The syntax comes from the [Logseq docs](https://docs.logseq.com/) and the source code of version 0.10.15.

## Install

```
npx skills add NHTanvir/logseq-skills
```

In Claude Code you can also run `/plugin marketplace add NHTanvir/logseq-skills`. Or copy the folders in `skills/` into `.claude/skills/`. Copy `logseq-markdown` in any case, because the others use its linter. The linter needs Python 3.11 or newer and nothing else.

## Skills

| Skill | Use it to |
|---|---|
| [logseq-markdown](skills/logseq-markdown/SKILL.md) | Write pages: blocks, properties, links, tasks, embeds. Has the linter and a [table for Obsidian habits](skills/logseq-markdown/reference/not-obsidian.md) |
| [logseq-journals](skills/logseq-journals/SKILL.md) | Add to the right journal page, or collect several days |
| [logseq-queries](skills/logseq-queries/SKILL.md) | Write simple and advanced queries |
| [logseq-config](skills/logseq-config/SKILL.md) | Read the settings that change how files must look. Never writes them |
| [logseq-http-api](skills/logseq-http-api/SKILL.md) | Talk to the running app. Reads first, and asks before every write |

## Use

Ask your agent: "Add a meeting note with two tasks to today's Logseq journal." Or put this into the `AGENTS.md` or `CLAUDE.md` of your graph:

```
This folder is a Logseq graph. Load the logseq-markdown skill and read logseq/config.edn first.
Write every line as a block. Use key:: value properties, never YAML or callouts.
Run the linter after each edit and fix the errors in your own lines.
```

You can run the linter yourself. It never changes a file:

```
$ python3 skills/logseq-markdown/scripts/logseq_lint.py tests/fixtures/graph-bad --only pages/tasks.md pages/refs.md
pages/refs.md:4: error [duplicate-id] the same `id::` is at pages/refs.md:2
pages/refs.md:5: error [dangling-ref] no block in this graph has `id:: 99999999-0000-4c1e-9d6a-1b2c3d4e5f60`
pages/refs.md:6: error [brackets] `[[` and `]]` do not match up, as in `[[page]]`
pages/tasks.md:1: warning [checkbox] a checkbox is not a Logseq task, so task queries do not find it; write `TODO` or `DONE`
pages/tasks.md:2: warning [task-marker] `IN PROGRESS` is not a Logseq task marker; did you mean `IN-PROGRESS`?
pages/tasks.md:3: warning [priority] `[#D]` is not a priority; use `[#A]`, `[#B]` or `[#C]`
pages/tasks.md:5: error [timestamp] write `SCHEDULED: <2026-12-15 Tue>`, with a real date
pages/tasks.md:7: warning [weekday] 2026-12-15 is a Tue, not a Mon
4 errors, 4 warnings

$ python3 skills/logseq-markdown/scripts/logseq_lint.py tests/fixtures/graph-ok --journal 2026-12-13
file: journals/2026_12_13.md
title: Sun, 12/13/2026

$ python3 skills/logseq-markdown/scripts/logseq_lint.py tests/fixtures/graph-ok --page "Work/Ideas"
pages/Work___Ideas.md
```

## Linter options

| Option | Meaning |
|---|---|
| `GRAPH` | The folder that holds `logseq/config.edn` |
| `--only FILE ...` | Read the whole graph, but report only these files |
| `--strict` | Warnings also give exit code 1 |
| `--json` | Print JSON |
| `--journal DATE` | Print the file and title of a journal page, for `today` or a date like `2026-12-13` |
| `--page TITLE` | Print the file of a page |

| Exit code | Meaning |
|---|---|
| 0 | No errors. There may be warnings |
| 1 | Errors |
| 2 | Wrong use, not a file graph, or a file that cannot be read |

## Linter rules

| Level | Rules |
|---|---|
| Error | `outside-block`, `indent-jump`, `unclosed`, `brackets`, `query`, `property-name`, `bad-id`, `duplicate-id`, `dangling-ref`, `duplicate-page`, `timestamp`, `journal-name`, `page-name` |
| Warning | `yaml`, `checkbox`, `task-marker`, `priority`, `weekday`, `mixed-indent`, `property-syntax`, `namespace-name`, `query-operator`, `obsidian-callout`, `obsidian-embed`, `obsidian-alias` |

Queries on a page are checked for brackets, missing parts, inputs that do not match and unknown filters. The linter cannot tell whether a query finds the right blocks.

It reads the journal format, the file name format, the folders and the hidden files from your config.

## When to use something else

Use these skills when your notes live in a Logseq graph of Markdown files. If they live in Obsidian, use [obsidian-skills](https://github.com/obsidianmd/obsidian-skills). There is a [short comparison](docs/logseq-skills-vs-obsidian-skills.md).

## Questions

### How do I make Claude write Logseq blocks instead of Obsidian Markdown?

Install `logseq-markdown`. It tells the agent to write every line as a block and has a table from Obsidian syntax to Logseq syntax. The linter then warns about callouts, `![[embeds]]`, YAML and checkboxes that slipped through.

### Why does my ((block reference)) show as plain text?

Most often no block has that id. The target block needs a line `id:: uuid` with the same UUID. The linter reports such a link as `dangling-ref`, also when the target is on another page.

### How do I write a Logseq advanced query for open TODOs?

Use `(task ?b #{"TODO" "DOING"})` in the `:where` part of a `#+BEGIN_QUERY` block. The [queries skill](skills/logseq-queries/SKILL.md) has the whole query, sorted by priority, and others to copy.

### How do I add a block to today's Logseq journal from a script?

With the app open, send `logseq.Editor.appendBlockInPage` with the title of today's journal and your text to the local HTTP API. The [API skill](skills/logseq-http-api/SKILL.md) has the command. With the app closed, add a line that starts with `- ` to the file that `logseq_lint.py GRAPH --journal today` prints.

## Limits

- Only graphs of Markdown files. Not Logseq database graphs, Org files or whiteboards.
- The linter was tried on 104 pages and journals of Logseq's own docs, and on the small graphs in `tests/fixtures`, which are written by hand.
- The queries in the skill were checked for syntax only. They were not run in the app.
- The HTTP API skill was written from the docs and the source. The command is tested with a stand-in server, not with a running app.
- The linter can only suggest file names for graphs with `:file/name-format :triple-lowbar`. Older graphs have no such line in their config.
- A block indented by spaces is accepted, but skipped levels are only found with tabs.
- The linter does not know custom macros or plugin syntax.

## Contributing

```
pip install pytest==9.2.0 ruff==0.17.7
ruff check .
pytest
```

Please link to a Logseq docs page or source file for each new claim about its syntax.

## License

[MIT](LICENSE). This project is not part of Logseq.
