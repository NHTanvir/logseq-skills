# Obsidian and GitHub habits, and the Logseq form

| Habit | In Logseq | The linter says |
|---|---|---|
| YAML between `---` at the top | `key:: value` lines at the top | `yaml` |
| `> [!note] Text` | `#+BEGIN_NOTE`, the text, `#+END_NOTE` | `obsidian-callout` |
| `![[Page]]` | `{{embed [[Page]]}}` | `obsidian-embed` |
| `![[picture.png]]` | `![picture](../assets/picture.png)` | `obsidian-embed` |
| `[[Page\|text]]` | `[text]([[Page]])` | `obsidian-alias` |
| `[[Page#^block]]` | `((uuid))`, with `id:: uuid` in the target block | |
| `[[Page#Heading]]` | Link to the block of the heading with `((uuid))` | |
| `- [ ] task` | `- TODO task` | `checkbox` |
| `- [x] task` | `- DONE task` | `checkbox` |
| Paragraphs without a bullet | One block, `- text`, for each thought | `outside-block` |
| Lists indented by spaces | One tab for each level | `mixed-indent` |
| Folders for structure | Names such as `Work/Ideas`, in the file `Work___Ideas.md` | `namespace-name` |
| Dataview queries | `{{query ...}}` or `#+BEGIN_QUERY` | |
