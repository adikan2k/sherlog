"""No number is typed into the website (D-078): every number a reader sees, whole numbers
included, comes from site/data, written by scripts/export_site_data.py. This test reads each
page and component and fails on a digit in shown text: JSX text between tags (outside
`{...}`) and the string values of aria-label, title, alt and placeholder. Class names, sizes
and animation durations are not shown text and are not checked.

It is a source scan, not a parser: a span between tags that looks like code (it has `;`,
`=>`, `=`, `&&`, `||` or a keyword) is skipped, so a typed number hidden in odd code could
slip past. The pages are small and reviewed; the scan catches the ordinary mistake."""

import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
SHOWN_ATTRS = ("aria-label", "title", "alt", "placeholder")
_BETWEEN_TAGS = re.compile(r">([^<>]*)<")
_ATTR = re.compile(
    r"\b(" + "|".join(SHOWN_ATTRS) + r")\s*=\s*(?:\{\s*)?([\"'`])(.*?)\2",
    re.DOTALL,
)
_CODE = re.compile(r";|=>|&&|\|\||(?<![<>!])=|\b(return|const|let|function|import|export)\b")


def _strip_comments(source: str) -> str:
    source = re.sub(r"\{\s*/\*.*?\*/\s*\}", "", source, flags=re.DOTALL)
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*//.*$", "", source)


def _drop_expressions(text: str) -> str | None:
    """The text with each balanced {...} removed; None if the braces do not balance."""
    out, depth = [], 0
    for ch in text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0:
            out.append(ch)
    return "".join(out) if depth == 0 else None


def shown_text_with_digits(source: str) -> list[str]:
    """Each piece of shown text in a .tsx source that contains a digit."""
    source = _strip_comments(source)
    found = []
    for m in _BETWEEN_TAGS.finditer(source):
        span = m.group(1)
        text = _drop_expressions(span)
        if text is None or _CODE.search(text):
            continue
        if re.search(r"\d", text):
            found.append(text.strip())
    for m in _ATTR.finditer(source):
        if re.search(r"\d", m.group(3)):
            found.append(f'{m.group(1)}="{m.group(3)}"')
    return found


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


def test_no_page_shows_a_typed_number():
    files = sorted((SITE / "app").rglob("*.tsx")) + sorted((SITE / "components").rglob("*.tsx"))
    assert files, "no .tsx files found under site/app or site/components"
    offenders = {
        str(f.relative_to(SITE)): hits
        for f in files
        if (hits := shown_text_with_digits(f.read_text(encoding="utf-8")))
    }
    assert offenders == {}
