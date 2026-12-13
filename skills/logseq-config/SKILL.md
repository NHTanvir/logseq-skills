---
name: logseq-config
description: Reads logseq/config.edn and explains which settings change how files in a Logseq Markdown graph must be named and written, such as journal formats, file names, folders and task words. Use before writing into an unknown Logseq graph, or when a page or journal does not show up.
---

# Logseq config

Read `logseq/config.edn` in the graph. **Never write to it.** If a setting should change, show the user the line and let them change it, because some settings need renamed files.

Lines that start with `;;` are comments. A setting in a comment is not active, so its default counts.

## Settings that matter for files

| Key | Default | Meaning for you |
|---|---|---|
| `:preferred-format` | `"Markdown"` | With `"Org"`, stop. These skills only know Markdown |
| `:preferred-workflow` | `:now` | `:now` means `LATER`, `NOW`, `DONE`. `:todo` means `TODO`, `DOING`, `DONE` |
| `:journal/file-name-format` | `"yyyy_MM_dd"` | File names in the journals folder |
| `:journal/page-title-format` | `"MMM do, yyyy"` | Names of journal pages in links |
| `:file/name-format` | none, the old format | `:triple-lowbar` writes `a/b` as `a___b.md` |
| `:pages-directory` | `"pages"` | Folder for pages |
| `:journals-directory` | `"journals"` | Folder for journals |
| `:hidden` | `[]` | Files and folders that Logseq leaves out. Do not write there |
| `:default-templates` | `{:journals ""}` | Template for new journal pages |
| `:feature/enable-journals?` | `true` | Whether the graph uses journals |
| `:property/separated-by-commas` | none | More properties where commas separate pages |
| `:macros` | `{}` | Own `{{name ...}}` shortcuts. Do not "fix" them |

## A journal does not show up

1. Compare its name with `:journal/file-name-format`. The setting only counts for new journals, and older files keep their names until somebody renames them.
2. Run the linter of the `logseq-markdown` skill. `journal-name` marks files that do not fit.
3. Check `:hidden`.

## A page appears twice, or under a strange name

Look for two files whose names differ only in upper and lower case, and for a `title::` property that gives another name. The linter reports both as `duplicate-page`. Let the user decide which page stays.
