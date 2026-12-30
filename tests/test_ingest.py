"""Tests for the DNS-log ingest: payload shapes, filtering, and the 0600 output rule.

No network here. The AdGuard API path is exercised against saved payloads of the two documented
response shapes (see scripts/ingest.py docstring), not against a live resolver.
"""

from __future__ import annotations

import json
import pathlib
import stat

import ingest
import pytest

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


def run(argv, capsys=None):
    """Run main() with argv and return (exit code, stdout)."""
    import sys

    argv = ["ingest"] + argv
    old, sys.argv = sys.argv, argv
    try:
        code = ingest.main()
    finally:
        sys.argv = old
    return code, (capsys.readouterr().out if capsys else "")


# ------------------------------------------------------------------ payloads


def test_stats_shape_yields_ranked_domains(tmp_path):
    out = tmp_path / "domains.txt"
    code, _ = run(
        ["--file", str(FIXTURES / "adguard_stats.json"),
         "--out", str(out), "--candidates", str(tmp_path / "c.json")]
    )
    assert code == 0
    domains = out.read_text().split()
    # www.example-shop.co.uk and accounts.example-shop.co.uk collapse to the multi-label suffix
    assert "example-shop.co.uk" in domains
    # three subdomains collapse to the registrable domain
    assert "weather.example-service.com" not in domains
    assert "example-service.com" in domains


def test_querylog_shape_counts_repeats(tmp_path):
    payload = load("adguard_querylog.json")
    hosts = ingest.iter_hostnames(payload)
    kept, _ = ingest.build(hosts, collapse=True, keep=set(), min_count=1)
    by_domain = {row["domain"]: row["queries"] for row in kept}
    assert by_domain["example-shop.co.uk"] == 3   # two www hits + one apex
    assert by_domain["example-daily.com"] == 1


def test_unrecognised_payload_is_refused(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"nope": []}))
    with pytest.raises(SystemExit):
        ingest.iter_hostnames(json.loads(bad.read_text()))


# ------------------------------------------------------------------ collapse


@pytest.mark.parametrize(
    "host,want",
    [
        ("a.b.example.com", "example.com"),
        ("example.com", "example.com"),
        ("shop.example.co.uk", "example.co.uk"),
        ("news.bbc.co.uk", "bbc.co.uk"),
        ("x.example.com.au", "example.com.au"),
        ("deep.sub.example.io", "example.io"),
    ],
)
def test_registrable_domain(host, want):
    assert ingest.registrable(host) == want


def test_no_collapse_keeps_hostnames(tmp_path):
    hosts = ingest.iter_hostnames(load("adguard_querylog.json"))
    kept, _ = ingest.build(hosts, collapse=False, keep=set(), min_count=1)
    assert "www.example-shop.co.uk" in {row["domain"] for row in kept}


# ----------------------------------------------------------------- filtering


@pytest.mark.parametrize(
    "host,reason",
    [
        ("192.168.1.55", "ip-literal"),
        ("printer.local", "local"),
        ("in-addr.arpa", "local"),
        ("not_a_hostname", "not-a-hostname"),
    ],
)
def test_local_and_literal_hosts_are_rejected(host, reason):
    assert ingest.reject_reason(host) == reason


def test_infra_cdn_is_dropped_but_keep_overrides_it():
    hosts = [("d3p8z1w9kq0x.cloudfront.net", 400)]
    kept, dropped = ingest.build(hosts, collapse=True, keep=set(), min_count=1)
    assert kept == [] and dropped["infra"] == 400

    kept, _ = ingest.build(hosts, collapse=True, keep={"cloudfront.net"}, min_count=1)
    assert [row["domain"] for row in kept] == ["cloudfront.net"]


def test_min_count_drops_the_single_visit_long_tail():
    hosts = [("api.single-probe.io", 1), ("example-daily.com", 9)]
    kept, dropped = ingest.build(hosts, collapse=True, keep=set(), min_count=2)
    assert [row["domain"] for row in kept] == ["example-daily.com"]
    assert dropped["below-min-count"] == 1


# -------------------------------------------------------------------- output


def test_output_is_owner_only_and_prints_the_next_command(tmp_path, capsys):
    out = tmp_path / "domains.txt"
    code, printed = run(
        ["--file", str(FIXTURES / "adguard_stats.json"), "--out", str(out), "--candidates", str(tmp_path / "c.json")],
        capsys,
    )
    assert code == 0
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert "--input" in printed and "enumerate.py" in printed
    assert "PII" in printed


def test_ranked_output_leads_with_the_most_queried_domain(tmp_path, capsys):
    out = tmp_path / "domains.txt"
    run(
        ["--file", str(FIXTURES / "adguard_stats.json"), "--out", str(out), "--candidates", str(tmp_path / "c.json")],
        capsys,
    )
    first = out.read_text().split()[0]
    # example-service.com is the union of three subdomains: 180 + 25 + 60 = 265, ahead of
    # example-shop.co.uk at 210 + 40 = 250.
    assert first == "example-service.com"
