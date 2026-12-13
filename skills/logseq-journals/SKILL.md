---
name: logseq-journals
description: Adds notes, meeting minutes or tasks to a daily journal page in a Logseq graph made of Markdown files, at the right file name and without touching what is there. Use when the user asks to log something today, write a daily note, or collect the journals of some days in Logseq.
---

# Logseq journals

This works with the `logseq-markdown` skill. Load it too: it has the block syntax and the linter.

## Find the file

The name of a journal file comes from the config, so never guess it. Run the linter of `logseq-markdown`:

```
python3 ../logseq-markdown/scripts/logseq_lint.py GRAPH --journal today
file: journals/2026_12_13.md
title: Dec 13th, 2026
```

Use a date such as `2026-12-13` in place of `today` for other days. `file` is the file to edit. `title` is the name to use in links, like `[[Dec 13th, 2026]]`. The two formats are usually different. If `title` starts with `unknown format`, look at how other pages link to a journal.

Stop if the config has `:feature/enable-journals? false`, and ask the user where the note should go.

## Add to the page

1. Read the whole file if it exists. If not, create it. The user may have a template in `:default-templates {:journals "name"}`. Find the block with `template:: name`, and copy its children without any `template::` or `id::` lines.
2. Put your note at the end, as a new top block with children. Use a place in the middle only if the user names it.
3. Keep the last line break of the file, so that your first `-` starts on its own line.
4. Run the linter with `--only` and the journal file.

```markdown
- Call with the printer #[[Website Redesign]]
	- The proof is ready on Friday
	- TODO Send the logo
	  DEADLINE: <2026-12-16 Wed>
```

Today's page needs no date in the text: the page is the date. Link to a project page, so that the note shows up there too.

## Collect several days

Ask for the file of each day, and skip files that do not exist. Give the journal link for every point that you take over. Do not move or delete blocks in old journals: other pages may refer to them.
