"""Two eval reports have the same scores (D-080): every table cell but the latency columns."""

from scripts.same_scores import main

REPORT = """# Eval: olist, dev cases

| row | cases | cause | latency median s | latency p95 s |
|---|---|---|---|---|
| b1plus | 115 | 0.82 [0.74, 0.89] | 45.6 | 60.1 |
| agent | 115 | 0.88 [0.81, 0.93] | n/a (cached) | n/a (cached) |
"""


def write(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_same_scores_ignores_latency_and_names_a_changed_cell(tmp_path, capsys):
    a = write(tmp_path, "a.md", REPORT)
    slower = write(tmp_path, "slower.md", REPORT.replace("45.6", "99.9"))
    worse = write(tmp_path, "worse.md", REPORT.replace("0.88 [0.81, 0.93]", "0.87 [0.80, 0.92]"))

    assert main([a, slower]) == 0
    assert main([a, worse]) == 1
    out = capsys.readouterr().out
    assert "agent" in out and "cause" in out and "0.88" in out and "0.87" in out


def test_a_missing_row_or_table_is_a_difference(tmp_path, capsys):
    a = write(tmp_path, "a.md", REPORT)
    no_agent = write(tmp_path, "b.md", REPORT.rsplit("| agent", 1)[0])
    none = write(tmp_path, "c.md", "# Eval\n")

    assert main([a, no_agent]) == 1
    assert main([a, none]) == 1
    assert "agent" in capsys.readouterr().out


PAIRED = """| comparison | score | difference |
|---|---|---|
| agent vs b1plus | cause type | +0.06 |
| agent vs b1plus | owner | +0.13 |
"""


def test_rows_are_matched_by_content_and_extra_rows_are_named(tmp_path, capsys):
    a = write(tmp_path, "a.md", PAIRED)
    extra = PAIRED.replace(
        "| agent vs b1plus | cause",
        "| agent vs b1plus | triage | -0.01 |\n| agent vs b1plus | cause",
    )
    assert main([a, write(tmp_path, "extra.md", extra)]) == 0  # a newer report prints more
    out = capsys.readouterr().out
    assert "only in the second" in out and "triage" in out

    changed = extra.replace("| owner | +0.13 |", "| owner | +0.12 |")
    assert main([a, write(tmp_path, "changed.md", changed)]) == 1
    out = capsys.readouterr().out
    assert "owner" in out and "+0.13" in out and "+0.12" in out and "cause type" not in out
