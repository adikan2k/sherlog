"""No number is typed into the website (D-078): every number a reader sees, whole numbers
included, comes from site/data, written by scripts/export_site_data.py. This test reads each
page and component and fails on a digit in text a reader could see:

- JSX text between tags (HTML entities decoded; `{...}` expressions dropped, but a string
  literal that is a whole expression, `{"Run 1 of 3"}`, is kept);
- the string values of the props that are shown: aria-label, title, alt, placeholder, label,
  intro, heading, caption;
- any other string literal that reads as prose (it has a word and is not a class list),
  such as `label:` values in objects and string tuples in const arrays rendered later.

Class names, SVG geometry, sizes and animation values are not shown text and are not
checked. It is a source scan, not a parser: a span between tags that looks like code (`=>`,
`&&`, `||`, `=`) is skipped. The pages are small and reviewed; the scan catches the ordinary
mistake and each bypass a review found (see the fixtures)."""

import html
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
SHOWN_ATTRS = ("aria-label", "title", "alt", "placeholder", "label", "intro", "heading", "caption")
_BETWEEN_TAGS = re.compile(r">([^<>]*)<")
_ATTR = re.compile(
    r"(?<![\w-])(" + "|".join(SHOWN_ATTRS) + r")\s*=\s*(?:\{\s*)?([\"'`])(.*?)\2",
    re.DOTALL,
)
_CODE = re.compile(r"=>|&&|\|\||(?<![<>!])=")
_STRING = re.compile(r"(\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)")
_WORD = re.compile(r"[A-Za-z]{3,}")


def _strip_comments(source: str) -> str:
    source = re.sub(r"\{\s*/\*.*?\*/\s*\}", "", source, flags=re.DOTALL)
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*//.*$", "", source)


def _literal(expr: str) -> str | None:
    """The text of an expression that is a single string literal, `${...}` removed."""
    expr = expr.strip()
    if len(expr) >= 2 and expr[0] == expr[-1] and expr[0] in "\"'`":
        text = re.sub(r"\$\{[^}]*\}", "", expr[1:-1])
        # a "’" escape is one shown character, not the digits it is written with
        return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    return None


def _drop_expressions(text: str) -> str | None:
    """The text with each balanced {...} removed (a string-literal expression keeps its
    text); None if the braces do not balance."""
    out, depth, expr = [], 0, []
    for ch in text:
        if ch == "{":
            depth += 1
            if depth > 1:
                expr.append(ch)
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return None
            if depth == 0:
                out.append(_literal("".join(expr)) or "")
                expr = []
            else:
                expr.append(ch)
        elif depth == 0:
            out.append(ch)
        else:
            expr.append(ch)
    return "".join(out) if depth == 0 else None


def _is_prose(text: str) -> bool:
    """A string a reader could see: it has a word, and it is not a class list (a class list
    has at least half its tokens with -, :, [ or /)."""
    if not _WORD.search(text):
        return False
    tokens = text.split()
    classy = sum(1 for t in tokens if re.search(r"[-:\[/]", t))
    return classy * 2 < len(tokens) or len(tokens) == 1 and not classy


def shown_text_with_digits(source: str) -> list[str]:
    """Each piece of shown text in a .tsx source that contains a digit."""
    source = _strip_comments(source)
    found = []
    for m in _BETWEEN_TAGS.finditer(source):
        text = _drop_expressions(html.unescape(m.group(1)))
        if text is None or _CODE.search(text):
            continue
        if re.search(r"\d", text):
            found.append(text.strip())
    attr_spans = []
    for m in _ATTR.finditer(source):
        attr_spans.append(m.span(3))
        if re.search(r"\d", m.group(3)):
            found.append(f'{m.group(1)}="{m.group(3)}"')
    for m in _STRING.finditer(source):
        start = m.start()
        before = source[:start].rstrip()
        if before.endswith(("from", "import", "==", "!=")):
            continue  # an import path, or a comparison with a data key (`r.row === "b1plus"`)
        if before.endswith("=") and not before.endswith(("<=", ">=")):
            continue  # an attribute's value (the shown ones are checked above)
        if before.endswith("={") or any(a <= start + 1 < b for a, b in attr_spans):
            continue
        text = _literal(m.group(1)) or ""
        if _is_prose(text) and re.search(r"\d", text):
            found.append(text.strip())
    return list(dict.fromkeys(found))


FIXTURE = """
export function Bad({ data }) {
  const timing = { duration: 900, delay: 0.2 };
  return (
    <div className="w-4 text-2xl" style={{ height: 120 }}>
      {/* a comment with 3 in it is not shown */}
      <p>run 1 of 3</p>
      <button aria-label="14 checks">open</button>
      <span>{data.change}</span>
      <p>run {data.run} of {data.total}</p>
    </div>
  );
}
"""


def test_a_typed_number_is_caught_and_data_is_not():
    found = shown_text_with_digits(FIXTURE)

    assert "run 1 of 3" in found
    assert 'aria-label="14 checks"' in found
    assert len(found) == 2  # not className, style, duration, the comment, or {data.*}


def test_text_split_by_an_expression_is_still_checked():
    assert shown_text_with_digits("<p>week {data.week}, 20 weeks before</p>") == [
        "week , 20 weeks before"
    ]


# Each bypass the whole-branch review found (2026-12-02), now caught.
BYPASSES = {
    "an entity before the number": "<p>Sherlog&apos;s 3 stages</p>",
    "an English keyword in the text": "<p>A static export of 4 pages</p>",
    "a string-literal child": '<p>{"Run 1 of 3"}</p>',
    "a template-literal child": "<p>{`14 checks`}</p>",
    "a template with an expression": "<p>{`week ${w} of 20`}</p>",
    "a label prop": '<Section label="Step 3" title="Steps">x</Section>',
    "an intro prop": '<Section intro="Two 2 things" title="x">y</Section>',
    "an object's label rendered later": 'const items = [{ label: "Cause type, 2 rows" }];',
    "a string tuple rendered later": 'const G = [["Numbers come from code", "every 2 weeks"]];',
}


def test_each_known_bypass_is_caught():
    missed = [name for name, src in BYPASSES.items() if not shown_text_with_digits(src)]
    assert missed == []


NOT_SHOWN = {
    "class names in cn()": 'cn("flex min-w-0 gap-5 rounded-lg border p-6", x && "py-4")',
    "svg geometry": '<line strokeDasharray="4 4" /><svg viewBox={`0 0 ${W} ${H}`} />',
    "animation values": 'animate(d, { draw: ["0 0", "0 1"], backgroundSize: ["0% 2px", "100% 2px"] })',
    "scroll thresholds": 'onScroll({ enter: "bottom-=15% top", leave: "center top" })',
    "an import path": 'import { x } from "@/components/ui/button2";',
    "a unicode escape": 'const who = by === "code" ? "code\\u2019s check" : "the agent\\u2019s";',
}


def test_code_values_are_not_flagged():
    flagged = {name: shown_text_with_digits(src) for name, src in NOT_SHOWN.items()}
    assert {k: v for k, v in flagged.items() if v} == {}


def test_no_page_shows_a_typed_number():
    files = sorted((SITE / "app").rglob("*.tsx")) + sorted((SITE / "components").rglob("*.tsx"))
    assert files, "no .tsx files found under site/app or site/components"
    offenders = {
        str(f.relative_to(SITE)): hits
        for f in files
        if (hits := shown_text_with_digits(f.read_text(encoding="utf-8")))
    }
    assert offenders == {}
