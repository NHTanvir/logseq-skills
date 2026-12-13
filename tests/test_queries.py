"""Every query in the skill is checked by the linter. This tests the syntax, not what a query finds."""

import re
from pathlib import Path

from logseq_lint import Linter, read_config

ROOT = Path(__file__).parent.parent
SKILL = (ROOT / "skills/logseq-queries/SKILL.md").read_text("utf-8")


def problems(text):
    graph = ROOT / "tests/fixtures/graph-ok"
    linter = Linter(graph, read_config(graph))
    linter.check_text("pages/a.md", text)
    return [(found.rule, found.line) for found in linter.findings]


def test_simple_queries():
    queries = re.findall(r"^\| [^|]+ \| `(\{\{query .+\}\})` \|$", SKILL, flags=re.M)
    assert len(queries) >= 14
    assert problems("".join(f"- {query}\n" for query in queries)) == []


def test_advanced_queries():
    blocks = re.findall(r"^```markdown\n(.*?)^```", SKILL, flags=re.S | re.M)
    assert len(blocks) >= 11
    for block in blocks:
        assert block.startswith("- #+BEGIN_QUERY") and problems(block) == []
        declared, used = set(re.findall(r":in \$ (.*)", block)), block.split(":where")[1]
        for name in " ".join(declared).split():
            assert re.search(rf"{re.escape(name)}(?![\w-])", used), f"{name} is never used in:\n{block}"


def test_a_broken_query_would_be_found():
    block = re.findall(r"^```markdown\n(.*?)^```", SKILL, flags=re.S | re.M)[0]
    assert problems(block.replace('"LATER"})]', '"LATER"}]')) == [("query", 1)]
