"""Tests for the ledger's invariants.

These exist to lock in the things the README promises, not to re-run selftest:
jurisdiction guards, the 0600 write mode, the stdlib-only rule, and the masked view.
"""

from __future__ import annotations

import ast
import pathlib
import stat
import sys

import erasure
import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"


def run(argv):
    args = erasure.build_parser().parse_args(argv)
    return args.func(args)


def make_ledger(tmp_path, jurisdiction="CO"):
    path = tmp_path / "ledger.json"
    run(["--state", str(path), "init", "--subject", "self", "--jurisdiction", jurisdiction])
    return path, erasure.load_state(path)


# ----------------------------------------------------------------- arithmetic


def test_selftest_passes():
    erasure.cmd_selftest(None)


def test_machine_identity_uses_contract_sla_not_a_statute():
    deadlines = erasure.request_deadlines({"filed_on": "2026-11-01", "class": "machine"})
    assert deadlines["response"] == erasure.add_days(erasure.parse_date("2026-11-01"), 30)


def test_drop_cycle_drops_to_30_days_in_2027():
    assert erasure.drop_cycle_days(erasure.parse_date("2026-12-31")) == 45
    assert erasure.drop_cycle_days(erasure.parse_date("2027-01-01")) == 30


# ------------------------------------------------------------ jurisdiction


def test_colorado_filing_has_no_california_acknowledgment_duty():
    deadlines = erasure.request_deadlines(
        {"filed_on": "2026-08-01", "class": "controller", "jurisdiction": "CO"}
    )
    assert deadlines["ack"] is None
    assert deadlines["status_visible"] is None


def test_california_controller_does_have_the_acknowledgment_duty():
    deadlines = erasure.request_deadlines(
        {"filed_on": "2026-08-01", "class": "controller", "jurisdiction": "CA"}
    )
    assert deadlines["ack"] == erasure.add_business_days(erasure.parse_date("2026-08-01"), 10)


@pytest.mark.parametrize("juris", ["TX", "ZZ", "NY"])
def test_unknown_jurisdiction_refuses_to_invent_california_cites(juris):
    cites = erasure._cites("controller", juris)
    assert any("no cite table" in cite for cite in cites)


def test_empty_jurisdiction_means_california_but_an_unknown_one_never_does():
    """Blank is a declared default; an explicit foreign state is not."""
    assert any("1798.105" in cite for cite in erasure._cites("controller", ""))
    assert not any("1798.105" in cite for cite in erasure._cites("controller", "TX"))


# ------------------------------------------------------------------- ledger


def test_ledger_is_written_owner_only(tmp_path):
    path, _ = make_ledger(tmp_path)
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode == 0o600, f"ledger is {oct(mode)}, expected 0o600"


def test_init_creates_an_empty_identifier_skeleton_not_a_prompt_for_dob(tmp_path):
    _, state = make_ledger(tmp_path)
    ids = state["subject"]["identifiers"]
    assert ids["dob"] is None
    assert ids["names"] == [] and ids["zips"] == []


def test_show_masks_every_identifier(tmp_path, capsys):
    path, _ = make_ledger(tmp_path)
    run(["--state", str(path), "identifiers", "--names", "Tim Jacobs", "--emails", "tim@example.com"])
    run(["--state", str(path), "identifiers", "--show"])
    out = capsys.readouterr().out
    assert "example.com" in out          # domain kept, so you can tell accounts apart
    assert "tim@example.com" not in out  # local part masked
    assert "Tim Jacobs" not in out


def test_existing_ledger_is_not_overwritten_without_force(tmp_path):
    path, _ = make_ledger(tmp_path)
    with pytest.raises(SystemExit):
        run(["--state", str(path), "init", "--subject", "self"])


# ---------------------------------------------------------------- design rules


def test_ledger_tool_never_imports_a_network_module():
    """README rule 3: erasure.py makes zero network calls. Enforce it, not just document it."""
    tree = ast.parse((SCRIPTS / "erasure.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    offending = imported & {"socket", "ssl", "http", "urllib", "requests", "httpx", "ftplib", "smtplib"}
    assert offending == set(), f"erasure.py imported network modules: {sorted(offending)}"


def test_runtime_has_no_third_party_imports():
    """Same rule, weaker form: whatever the runtime imports must be stdlib."""
    stdlib = set(sys.stdlib_module_names)
    for script in SCRIPTS.glob("*.py"):
        tree = ast.parse(script.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            for name in names:
                assert name in stdlib or name == "__future__", f"{script.name} imports non-stdlib {name!r}"
