---
name: logseq-queries
description: Writes simple and advanced (Datalog) queries for Logseq graphs made of Markdown files, such as open tasks, overdue work, pages by property or recent journal notes, and checks their syntax. Use when the user wants a live list in Logseq, or when a Logseq query is broken.
---

# Logseq queries

1. Try a simple query first. Use an advanced one only for sorting, date ranges with a title, or joins.
2. Look at the config for the task words: `:now` graphs use `LATER` and `NOW`, `:todo` graphs use `TODO` and `DOING`.
3. Put the query in a block of its own.
4. Run the linter of the `logseq-markdown` skill on the page. It finds missing brackets and inputs that do not match. It cannot tell if a query finds the right blocks, so ask the user to look at the result in Logseq.

## Simple queries

| You want | Write |
|---|---|
| Open tasks | `{{query (task TODO DOING)}}` |
| Open tasks of a project | `{{query (and (task TODO) [[Website Redesign]])}}` |
| Important tasks | `{{query (and (task TODO LATER) (priority A))}}` |
| Tasks from this and last week's journals | `{{query (and (task TODO) (between -7d today))}}` |
| Blocks with one tag but not another | `{{query (and [[design]] (not [[archive]]))}}` |
| Blocks with one of two tags | `{{query (or [[design]] [[print]])}}` |
| Blocks with a property value | `{{query (property type book)}}` |
| Blocks that have a property at all | `{{query (property due-date)}}` |
| Pages with a property value | `{{query (page-property status active)}}` |
| Pages with a tag | `{{query (page-tags project)}}` |
| Pages directly below a name | `{{query (namespace "Work")}}` |
| Blocks sorted by a property | `{{query (and (property type book) (sort-by rating desc))}}` |
| Three random blocks | `{{query (and (property type quote) (sample 3))}}` |
| Text search, only in the desktop app | `{{query "printing costs"}}` |

- `between` only finds blocks on journal pages. It looks at the date of the page, not at `SCHEDULED` or `DEADLINE`.
- `property` finds blocks, and `page-property` finds pages. Do not mix page filters (`page`, `page-property`, `page-tags`, `namespace`) with block filters such as `task`.
- Logseq ignores a filter that it does not know, so a typing error gives too many results instead of a message. The linter reports it as `query-operator`.

## Advanced queries

The parts are a map with `:query`, and often `:title` and `:inputs`. Every name after `$` in `:in` needs one value in `:inputs`, in the same order.

Open tasks, the most important first:

```markdown
- #+BEGIN_QUERY
  {:title "Open tasks"
   :query [:find (pull ?b [*])
           :where
           (task ?b #{"TODO" "DOING" "NOW" "LATER"})]
   :result-transform (fn [result]
                       (sort-by (fn [b] (get b :block/priority "Z")) result))}
  #+END_QUERY
```

Tasks from the journals of the last 30 days:

```markdown
- #+BEGIN_QUERY
  {:title "Still open from the last 30 days"
   :query [:find (pull ?b [*])
           :in $ ?start ?end
           :where
           (task ?b #{"TODO" "DOING"})
           (between ?b ?start ?end)]
   :inputs [:-30d :today]}
  #+END_QUERY
```

Tasks whose deadline has passed:

```markdown
- #+BEGIN_QUERY
  {:title "Overdue"
   :query [:find (pull ?b [*])
           :in $ ?today
           :where
           [?b :block/deadline ?day]
           [(< ?day ?today)]
           [?b :block/marker ?marker]
           (not [(contains? #{"DONE" "CANCELED" "CANCELLED"} ?marker)])]
   :inputs [:today]}
  #+END_QUERY
```

Tasks that link to the page on which the query is:

```markdown
- #+BEGIN_QUERY
  {:title "Open tasks for this page"
   :query [:find (pull ?b [*])
           :in $ ?page
           :where
           [?p :block/name ?page]
           [?b :block/refs ?p]
           (task ?b #{"TODO" "DOING"})]
   :inputs [:query-page]}
  #+END_QUERY
```

Blocks that mention a page in the last week:

```markdown
- #+BEGIN_QUERY
  {:title "Design notes of this week"
   :query [:find (pull ?b [*])
           :in $ ?start ?end ?tag
           :where
           (between ?b ?start ?end)
           (page-ref ?b ?tag)]
   :inputs [:-7d :today "design"]}
  #+END_QUERY
```

Work that is due in the next seven days:

```markdown
- #+BEGIN_QUERY
  {:title "Due soon"
   :query [:find (pull ?b [*])
           :in $ ?start ?end
           :where
           [?b :block/deadline ?day]
           [(>= ?day ?start)]
           [(<= ?day ?end)]
           (task ?b #{"TODO" "DOING" "NOW" "LATER"})]
   :inputs [:today :+7d]}
  #+END_QUERY
```

Tasks that are scheduled for today:

```markdown
- #+BEGIN_QUERY
  {:title "Scheduled today"
   :query [:find (pull ?b [*])
           :in $ ?today
           :where
           [?b :block/scheduled ?today]
           (task ?b #{"TODO" "DOING" "NOW" "LATER"})]
   :inputs [:today]}
  #+END_QUERY
```

Tasks that wait for somebody, in one list without page names:

```markdown
- #+BEGIN_QUERY
  {:title "Waiting"
   :query [:find (pull ?b [*])
           :where
           (task ?b #{"WAITING" "WAIT"})]
   :group-by-page? false}
  #+END_QUERY
```

What got done in the last week, folded up at first:

```markdown
- #+BEGIN_QUERY
  {:title "Done this week"
   :query [:find (pull ?b [*])
           :in $ ?start ?end
           :where
           (task ?b #{"DONE"})
           (between ?b ?start ?end)]
   :inputs [:-7d :today]
   :collapsed? true}
  #+END_QUERY
```

Blocks with a property value, such as `type:: meeting`, that link to this page:

```markdown
- #+BEGIN_QUERY
  {:title "Meetings about this page"
   :query [:find (pull ?b [*])
           :in $ ?page
           :where
           (property ?b :type "meeting")
           (page-ref ?b ?page)]
   :inputs [:query-page]}
  #+END_QUERY
```

Open tasks on the pages that are tagged `project`:

```markdown
- #+BEGIN_QUERY
  {:title "Open project tasks"
   :query [:find (pull ?b [*])
           :where
           [?t :block/name "project"]
           [?p :block/tags ?t]
           [?b :block/page ?p]
           (task ?b #{"TODO" "DOING"})]}
  #+END_QUERY
```

## Common mistakes

- `page-ref` also finds the children of a block that has the link.
- Page names in advanced queries are lower case: `[?p :block/name "website redesign"]`.
- Property names are keywords: `(property ?b :type "book")`.
- Use `?b` for blocks and `?p` for pages. The built-in rules expect these names.
- Dates for `:inputs` look like `:today`, `:-7d`, `:+2w`, `:-1m`.
- The query language has no writes. To change the tasks you find, edit their pages.

More about the language is in the [Logseq docs](https://docs.logseq.com/#/page/advanced%20queries).
