# logseq-skills vs obsidian-skills

The idea is the same: teach an agent the syntax of a notes app. The apps are different, so the choice follows from where your notes are.

| | logseq-skills | [obsidian-skills](https://github.com/obsidianmd/obsidian-skills) |
|---|---|---|
| For | Logseq graphs of Markdown files | Obsidian vaults |
| Made by | An independent project, not by Logseq | The makers of Obsidian |
| Covers | Pages, journals, queries, config, local HTTP API | Obsidian Markdown, Bases, JSON Canvas, the Obsidian command line and more |
| Checks the result | Yes, with a linter for the whole graph | Not part of the pack when we looked on 2026-12-13 |
| Controls the app | Through the local HTTP API, and asks before every write | Through the Obsidian command line |

Both packs use the open [Agent Skills](https://agentskills.io/specification) format, so you can install both when you use both apps. Do not let an agent write Obsidian syntax into a Logseq graph: callouts, `![[embeds]]` and links with `|` are written in another way there. The [table of differences](../skills/logseq-markdown/reference/not-obsidian.md) shows how.
