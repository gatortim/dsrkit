"""Tests for importing someone else's broker list.

The point of this path is de-duplication: three registries list the same company under three
capitalisations, and a ledger that writes to it three times has failed at the one thing it is for.
"""

from __future__ import annotations

import pathlib

import erasure
import pytest

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"


def run(argv):
    args = erasure.build_parser().parse_args(argv)
    return args.func(args)


def import_fdb(tmp_path, *extra):
    path = tmp_path / "ledger.json"
    run(["--state", str(path), "init", "--subject", "self", "--jurisdiction", "CO"])
    run(["--state", str(path), "targets", "import", "--fdb", str(FIXTURES / "fdb_brokers.json"), *extra])
    return erasure.load_state(path)


def by_name(state):
    return {t["name"].lower(): t for t in state["targets"].values()}


def test_one_registry_filing_per_company_despite_capitalisation(tmp_path):
    state = import_fdb(tmp_path, "--corrections", str(FIXTURES / "fdb_more_brokers.json"))
    compact = [t for t in state["targets"].values() if "compact information" in t["name"].lower()]
    assert len(compact) == 1, [t["name"] for t in compact]
    # CA has the address, OR has the request URL: the merged target keeps both.
    assert compact[0]["email"] == "privacy@compact.example"
    assert compact[0]["portal"] == "https://compact.example/privacy"


def test_a_shared_name_with_a_different_privacy_address_stays_two_companies(tmp_path):
    """"AZ Direct GmbH" and "AZ Direct AG" differ only in their legal form, and are Austrian and
    Swiss registrants. One target would send a Swiss request to an Austrian address."""
    state = import_fdb(tmp_path)
    names = {t["name"] for t in state["targets"].values()}
    assert {"AZ Direct GmbH", "AZ Direct AG"} <= names
    emails = {t["email"] for t in state["targets"].values() if t["name"].startswith("AZ Direct")}
    assert emails == {"datenschutz@az-direct.com", "datenschutz@az-direct.ch"}


def test_a_later_registration_hands_its_address_to_the_company_it_names(tmp_path):
    state = import_fdb(tmp_path)
    civic = by_name(state)["civic element llc"]
    assert civic["email"] == "ops@civicelement.example"


def test_a_dead_registry_address_is_replaced_by_the_one_on_the_company_page(tmp_path):
    state = import_fdb(tmp_path, "--corrections", str(FIXTURES / "fdb_more_brokers.json"))
    bounced = by_name(state)["bounced address llc"]
    assert bounced["email"] == "privacy@bounced.example"
    assert bounced["portal"] == "https://bounced.example/privacy"


def test_a_closed_broker_is_not_imported(tmp_path):
    state = import_fdb(tmp_path, "--corrections", str(FIXTURES / "fdb_more_brokers.json"))
    assert "closed broker llc" not in by_name(state)


def test_a_platform_is_a_controller_not_a_broker(tmp_path):
    state = import_fdb(tmp_path)
    assert by_name(state)["adobe"]["class"] == "controller"
    assert by_name(state)["compact information systems, llc"]["class"] == "broker"


def test_import_is_capped_by_limit(tmp_path):
    state = import_fdb(tmp_path, "--limit", "2")
    assert len(state["targets"]) == 2


def test_importing_the_same_list_twice_does_not_double_the_ledger(tmp_path):
    """The upstream list is refreshed hourly; a second import is a refresh, not a second pass."""
    import_fdb(tmp_path)
    path = tmp_path / "ledger.json"
    before = len(erasure.load_state(path)["targets"])
    run(["--state", str(path), "targets", "import", "--fdb", str(FIXTURES / "fdb_brokers.json")])
    assert len(erasure.load_state(path)["targets"]) == before


def test_a_file_that_is_not_a_broker_list_is_refused(tmp_path):
    junk = tmp_path / "not_a_list.json"
    junk.write_text('{"nope": []}')
    path = tmp_path / "ledger.json"
    run(["--state", str(path), "init", "--subject", "self", "--jurisdiction", "CO"])
    with pytest.raises(SystemExit):
        run(["--state", str(path), "targets", "import", "--fdb", str(junk)])


def test_imported_targets_can_be_filed_against(tmp_path):
    """The whole point: an imported target is a filable target, not a note."""
    state = import_fdb(tmp_path)
    target_id = next(k for k, t in state["targets"].items() if t["email"])
    path = tmp_path / "ledger.json"
    run(["--state", str(path), "file", "--target", target_id, "--method", "email"])
