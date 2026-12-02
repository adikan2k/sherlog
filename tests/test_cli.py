import duckdb

from agent.cli import main
from tests import toy


def load_args(tmp_path, raw="raw"):
    return [
        "load",
        "--dataset",
        "toy",
        "--config",
        str(toy.TOY_DIR),
        "--raw",
        str(tmp_path / raw),
        "--db",
        str(tmp_path / "t.duckdb"),
    ]


def test_load_command_builds_the_database(tmp_path, capsys):
    toy.write_toy_raw(tmp_path / "raw")
    assert main(load_args(tmp_path)) == 0
    out = capsys.readouterr().out
    assert "sales" in out and "4,270" in out and "fingerprint" in out
    with duckdb.connect(str(tmp_path / "t.duckdb"), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 4270


def test_load_command_reports_a_missing_file(tmp_path, capsys):  # Review Focus 4
    assert main(load_args(tmp_path, raw="nowhere")) == 2
    err = capsys.readouterr().err
    assert "sales.csv" in err
    assert "Traceback" not in err


def run_args(tmp_path, toy_db, toy_ctx, metric="sales", week="2024-06-24"):
    return [
        "run",
        "--dataset",
        "toy",
        "--config",
        str(toy.TOY_DIR),
        "--db",
        str(toy_db),
        "--context",
        str(toy_ctx.context_dir),
        "--metric",
        metric,
        "--week",
        week,
        "--out",
        str(tmp_path / "run.json"),
    ]


def test_run_command_prints_and_saves(tmp_path, toy_db, toy_ctx, capsys):
    assert main(run_args(tmp_path, toy_db, toy_ctx)) == 0
    assert "VERDICT" in capsys.readouterr().out
    assert (tmp_path / "run.json").is_file()


def test_cli_rejects_unknown_metric(tmp_path, toy_db, toy_ctx, capsys):  # Review Focus 2
    assert main(run_args(tmp_path, toy_db, toy_ctx, metric="nope")) == 2
    err = capsys.readouterr().err
    assert "nope" in err and "sales" in err and "Traceback" not in err  # lists the valid metrics


def test_cli_rejects_week_outside_data(tmp_path, toy_db, toy_ctx, capsys):  # Review Focus 2
    assert main(run_args(tmp_path, toy_db, toy_ctx, week="2030-01-07")) == 2
    err = capsys.readouterr().err
    assert "2024-01-01" in err and "2024-07-22" in err  # the data range


def test_cli_rejects_non_monday(tmp_path, toy_db, toy_ctx, capsys):  # Review Focus 1
    assert main(run_args(tmp_path, toy_db, toy_ctx, week="2024-06-26")) == 2
    assert "2024-06-24" in capsys.readouterr().err  # names the Monday


def test_cli_rejects_a_bad_date(tmp_path, toy_db, toy_ctx, capsys):
    assert main(run_args(tmp_path, toy_db, toy_ctx, week="June 24")) == 2
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_cli_reports_a_missing_database(tmp_path, toy_db, toy_ctx, capsys):
    args = run_args(tmp_path, toy_db, toy_ctx)
    args[args.index("--db") + 1] = str(tmp_path / "nowhere.duckdb")
    assert main(args) == 2
    assert "load" in capsys.readouterr().err  # tells the user how to build it


# --- D-077: the CLI's input check, public so the MCP server can use the same rules -------


def test_check_request_returns_what_the_cli_needs(tmp_path, toy_db, toy_ctx):
    from agent.cli import check_request

    got = check_request(
        "toy", "sales", "2024-06-24", config_dir=toy.TOY_DIR, db=toy_db, context=toy_ctx.context_dir
    )
    config, alert, db_path, context_dir = got
    assert (
        config.dataset == "toy"
        and alert.metric == "sales"
        and str(alert.week_start) == "2024-06-24"
    )
    assert db_path == toy_db and context_dir == toy_ctx.context_dir


def test_check_request_refuses_with_the_clis_sentences(tmp_path, toy_db, toy_ctx):
    from agent.cli import check_request

    def check(metric="sales", week="2024-06-24", db=toy_db, context=toy_ctx.context_dir):
        return check_request("toy", metric, week, config_dir=toy.TOY_DIR, db=db, context=context)

    assert "sales" in check(metric="nope")
    assert "YYYY-MM-DD" in check(week="June 24")
    assert "2024-06-24" in check(week="2024-06-26")  # names the Monday
    assert "2024-07-22" in check(week="2030-01-07")  # the data range
    assert "load" in check(db=tmp_path / "nowhere.duckdb")
    assert "context" in check(context=tmp_path / "nowhere")
