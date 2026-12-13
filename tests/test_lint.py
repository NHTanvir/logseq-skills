import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from logseq_lint import EdnError, format_date, is_journal_name, main, page_file_name, read_config, read_edn

ROOT = Path(__file__).parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
CONFIG = "{:file/name-format :triple-lowbar}"


def lint(capsys, graph, *options):
    code = main([str(graph), "--json", *options])
    return code, json.loads(capsys.readouterr().out)["findings"]


@pytest.fixture
def page(tmp_path, capsys):
    (tmp_path / "logseq").mkdir()
    (tmp_path / "logseq" / "config.edn").write_text(CONFIG)
    (tmp_path / "pages").mkdir()

    def check(text):
        (tmp_path / "pages" / "a.md").write_text(text, "utf-8")
        return [(f["rule"], f["line"]) for f in lint(capsys, tmp_path)[1]]

    return check


def test_good_graph_is_clean(capsys):
    assert lint(capsys, FIXTURES / "graph-ok", "--strict") == (0, [])


def test_bad_graph_reports_each_problem(capsys):
    code, found = lint(capsys, FIXTURES / "graph-bad")
    assert code == 1
    assert {(Path(f["file"]).stem, f["line"], f["rule"]) for f in found} == {
        ("2026-12-13", 0, "journal-name"), ("2026_02_30", 0, "journal-name"), ("Work%2FIdeas", 0, "namespace-name"),
        ("obsidian", 1, "obsidian-callout"), ("obsidian", 2, "obsidian-embed"), ("obsidian", 3, "obsidian-alias"),
        ("queries", 1, "query"), ("queries", 2, "query"), ("queries", 6, "query"), ("queries", 10, "unclosed"),
        ("refs", 4, "duplicate-id"), ("refs", 5, "dangling-ref"), ("refs", 6, "brackets"), ("same page", 0, "duplicate-page"),
        ("structure", 1, "yaml"), ("structure", 4, "outside-block"), ("structure", 6, "indent-jump"), ("structure", 7, "outside-block"),
        ("structure", 9, "property-name"), ("structure", 11, "property-syntax"), ("structure", 12, "bad-id"),
        ("tasks", 1, "checkbox"), ("tasks", 2, "task-marker"), ("tasks", 3, "priority"), ("tasks", 5, "timestamp"), ("tasks", 7, "weekday"),
    }  # fmt: skip


def test_blocks_and_children(page):
    assert page("- a\n\t- b\n\t  more\n- c") == []
    assert page("- a\n\t\t- b") == [("indent-jump", 2)]
    assert page("## Heading\n\t- child\n## Next\n- x") == []


def test_code_is_left_alone(page):
    assert page("- ```\n  [[ - x\n  ![[y]]\n  ```\n- `((6571a2f0-0000-4c1e-9d6a-1b2c3d4e5f60))` and `[[`") == []


def test_property_names(page):
    assert page("- a\n  due-date:: x\n  std:: ") == []
    assert page("- a\n  due date:: x") == [("property-name", 2)]
    assert page("- text that says std::vector") == []


def test_repeating_task_and_impossible_date(page):
    assert page("- TODO a\n  SCHEDULED: <2026-12-15 Tue 7:00 .+1d>") == []
    assert page("- TODO a\n  DEADLINE: <2026-02-30 Mon>") == [("timestamp", 2)]


def test_refs_are_found_on_other_pages(page, tmp_path):
    uuid = "6571a2f0-0000-4c1e-9d6a-1b2c3d4e5f60"
    (tmp_path / "pages" / "b.md").write_text(f"- x\n  id:: {uuid}\n")
    assert page(f"- (({uuid.upper()}))") == []


def test_query_inputs_must_match(page):
    query = "- #+BEGIN_QUERY\n  {{:query [:find ?b :in $ ?a % :where (x ?a)] :inputs [{}]}}\n  #+END_QUERY"
    assert page(query.format(":today")) == []
    assert page(query.format("")) == [("query", 1)]
    assert page(query.format(":today [[(x ?b) [?b :a ?a]]]")) == []
    assert page(query.format(":today [] 3")) == [("query", 1)]


def test_hidden_files_and_only(capsys):
    assert lint(capsys, FIXTURES / "graph-bad", "--only", "pages/obsidian.md")[0] == 0
    assert lint(capsys, FIXTURES / "graph-bad", "--only", "pages/obsidian.md", "--strict")[0] == 1
    assert main([str(FIXTURES / "graph-ok"), "--only", "notes.md"]) == 2


def test_edn():
    text = '{:a "x;y \\"z\\"" ; note }\n :b #{1 2} #_ :gone :c [\\} #"[}]" (fn [x] x)], :d #_(1 2) nil}'
    data = read_edn(text)
    assert data[":a"] == 'x;y "z"' and data[":b"] == ["1", "2"] and data[":d"] == "nil" and len(data[":c"]) == 3
    for broken in ("{:a", "[1)", "}", '"open', "{:a}", "", "1 2"):
        with pytest.raises(EdnError):
            read_edn(broken)
    with pytest.raises(EdnError):
        read_edn("[" * 50000)


def test_config(tmp_path):
    config = read_config(FIXTURES / "graph-ok")
    assert (config.journal_file, config.pages, config.hidden) == ("yyyy_MM_dd", "pages", ("archived", "notes.md"))
    assert main([str(tmp_path)]) == 2


def test_dates(capsys):
    day = dt.date(2026, 12, 3)
    assert format_date(day, "MMM do, yyyy") == "Dec 3rd, 2026"
    assert format_date(dt.date(2026, 1, 11), "EEEE, do MMMM") == "Sunday, 11th January"
    assert format_date(day, "yyyy年MM月dd日") == "2026年12月03日"
    assert format_date(day, "yyyy-QQ") is None
    assert is_journal_name("2026-12-13", "yyyy-MM-dd") and not is_journal_name("2026-13-13", "yyyy-MM-dd")
    assert is_journal_name("Dec 13th, 2026", "MMM do, yyyy") is None
    assert main([str(FIXTURES / "graph-ok"), "--journal", "2026-12-13"]) == 0
    assert capsys.readouterr().out == "file: journals/2026_12_13.md\ntitle: Sun, 12/13/2026\n"
    assert main([str(FIXTURES / "graph-ok"), "--journal", "tomorrow"]) == 2


def test_page_file_names():
    assert page_file_name("Work/Ideas") == "Work___Ideas.md"
    assert page_file_name("What? 100%25") == "What%3F 100%2525.md"
    assert page_file_name("../../.hidden") == "%2E.___..___.hidden.md"
    assert page_file_name("a_/b") == "a%5F___b.md"


def test_examples_in_the_skills_are_valid(page):
    """Every Markdown example in the skills goes through the linter itself."""
    count = 0
    for path in sorted(ROOT.glob("skills/*/SKILL.md")):
        for block in re.findall(r"^```markdown\n(.*?)^```", path.read_text("utf-8"), flags=re.S | re.M):
            assert page(block) == [], path
            count += 1
    assert count >= 2


def test_unknown_query_filter_is_reported(page):
    assert page('- {{query (and (tasks TODO) [[a (b) c]] "x (y z)")}}') == [("query-operator", 1)]


def test_formulas_are_left_alone(page):
    assert page("- $$\n  {{a}\n  [[\n  $$\n- price $x_{{1}$ ok\n- [[broken") == [("brackets", 6)]


def test_yaml_title_names_the_page(page, tmp_path):
    (tmp_path / "pages" / "b.md").write_text("title:: Plan\n\n- x\n")
    assert page("---\ntitle: 'plan'\n---\n- x") == [("yaml", 1), ("duplicate-page", 0)]
    found = json.loads(_json(tmp_path))["findings"]
    assert [(f["file"], f["rule"]) for f in found] == [("pages/a.md", "yaml"), ("pages/b.md", "duplicate-page")]


def _json(graph):
    script = ROOT / "skills/logseq-markdown/scripts/logseq_lint.py"
    return subprocess.run([sys.executable, script, graph, "--json"], capture_output=True, text=True, check=False).stdout
