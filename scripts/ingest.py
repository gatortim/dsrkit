#!/usr/bin/env python3
"""ingest.py - turn a DNS query log into a ranked candidate list for enumerate.py.

Why this exists: enumerate.py needs a list of domains, and the honest way to build one is to look at
what your devices actually contacted rather than at a listicle of "top 100 data brokers". A resolver
that already sits in front of your household (AdGuard Home) has that answer, dated, for free.

Design rules:
  1. Read-only. One GET to the AdGuard API, or a JSON file you exported yourself. It never writes to
     the resolver, never changes a filter list, never touches the ledger.
  2. A domain is a lead, not a finding. This tool ranks leads and drops the obvious infrastructure;
     enumerate.py decides whether a company actually publishes an intake.
  3. Output is browsing-derived data. Written 0600, and .gitignore already excludes domains.txt.
  4. No credentials on the command line - they end up in shell history and in `ps`. Use
     --password-file, or ADGUARD_USER / ADGUARD_PASS in the environment.

Inputs accepted:
  * AdGuard `/control/stats` response     -> {"top_queried_domains": [{"example.org": 42}, ...]}
  * AdGuard `/control/querylog` response  -> {"data": [{"question": {"name": "example.org"}, ...}, ...]}

stdlib only. Exit codes: 0 ok, 2 nothing usable found.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:3000"

# Multi-label public suffixes worth collapsing correctly. Deliberately partial - a real job for the
# Public Suffix List, which would be a dependency this repo will not take. An unknown suffix falls
# back to "last two labels", which is wrong for a handful of ccTLDs and harmless: the wrong target is
# probed, graded NO-POLICY, and dropped.
MULTI_LABEL_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "ltd.uk", "plc.uk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au", "id.au",
    "co.nz", "net.nz", "org.nz", "govt.nz",
    "co.jp", "ne.jp", "or.jp", "ac.jp", "go.jp",
    "com.br", "net.br", "org.br", "gov.br",
    "com.mx", "com.ar", "com.co", "com.pe", "com.ve", "com.ec",
    "co.in", "net.in", "org.in", "gov.in",
    "com.cn", "net.cn", "org.cn", "gov.cn",
    "com.hk", "com.sg", "com.my", "com.ph", "com.vn", "com.tw",
    "co.kr", "or.kr", "co.za", "org.za", "co.il", "com.tr", "com.sa", "com.eg",
    "co.ke", "com.ng", "com.pk", "com.ua", "com.pl", "com.ru", "msk.ru", "spb.ru",
    "co.id", "co.th", "com.es", "com.pt", "com.gr", "com.it", "com.de",
}

# Pure delivery and telemetry edges. A CDN hostname is not a controller that holds a decision about
# you, and probing 40 of them per run is how a 600-domain list becomes a 3-hour crawl. Override with
# --keep when a name in here is actually a company you want to file against.
INFRA_SUFFIXES = {
    "cloudfront.net", "akamaized.net", "akamaihd.net", "akamaitechnologies.com", "edgekey.net",
    "edgesuite.net", "llnwd.net", "fastly.net", "fastlylb.net", "cdn77.org", "stackpathdns.com",
    "gvt1.com", "gvt2.com", "gstatic.com", "googleusercontent.com", "1e100.net",
    "mzstatic.com", "cdn-apple.com", "aaplimg.com", "icloud-content.com",
    "cloudflare-dns.com", "dns.google", "quad9.net", "opendns.com",
    "windowsupdate.com", "windows.com", "msedge.net", "trafficmanager.net", "azureedge.net",
    "digicert.com", "sectigo.com", "letsencrypt.org", "ocsp.pki.goog",
    "ntp.org", "pool.ntp.org", "time.nist.gov",
}

LOCAL_SUFFIXES = (
    ".local", ".localdomain", ".lan", ".home", ".home.arpa", ".internal", ".intranet", ".test",
    ".invalid", ".example", ".arpa", ".onion",
)

IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
HOSTNAME = re.compile(r"^(?!-)[a-z0-9-]{1,63}(\.(?!-)[a-z0-9-]{1,63})+$")


# ----------------------------------------------------------------------- input


def fetch_stats(base: str, user: str, password: str, timeout: float, querylog: bool) -> dict:
    path = "/control/querylog?limit=5000" if querylog else "/control/stats"
    url = base.rstrip("/") + path
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    request = urllib.request.Request(url, headers={"Authorization": f"Basic {token}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def payload_from_args(args) -> dict:
    if args.source == "file":
        text = pathlib.Path(args.file).expanduser().read_text(encoding="utf-8")
        return json.loads(text)
    user = args.user or os.environ.get("ADGUARD_USER")
    password = os.environ.get("ADGUARD_PASS")
    if args.password_file:
        password = pathlib.Path(args.password_file).expanduser().read_text(encoding="utf-8").strip()
    if not user or not password:
        raise SystemExit(
            "no credentials: pass --user and --password-file, or set ADGUARD_USER / ADGUARD_PASS.\n"
            "AdGuard Home has no read-only role, so this account is an admin - create a second admin\n"
            "for the timer rather than reusing yours, and keep the file 0600."
        )
    return fetch_stats(args.base, user, password, args.timeout, args.querylog)


def iter_hostnames(payload) -> list[tuple[str, int]]:
    """Return (hostname, weight) pairs from either documented AdGuard payload shape."""
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        items = payload["data"]
    elif isinstance(payload, dict) and isinstance(payload.get("top_queried_domains"), list):
        items = payload["top_queried_domains"]
    else:
        raise SystemExit("unrecognised payload: expected top_queried_domains or data[] (see module docstring)")

    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = None
        weight = 1
        # /control/querylog item
        question = item.get("question")
        if isinstance(question, dict):
            name = question.get("name")
        # /control/stats entry: one key holding the domain, one holding the count
        if name is None:
            keys = [k for k in item if k not in ("domain", "domain_or_ip")]
            if len(keys) == 1 and isinstance(item[keys[0]], (int, float)):
                name, weight = keys[0], int(item[keys[0]])
            elif isinstance(item.get("domain"), str):
                name, weight = item["domain"], int(item.get("domain_or_ip") or 1)
        if isinstance(name, str) and name.strip():
            out.append((name.strip().rstrip(".").lower(), weight))
    return out


# ------------------------------------------------------------------- filtering


def registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) < 2:
        return host
    if ".".join(labels[-2:]) in MULTI_LABEL_SUFFIXES and len(labels) >= 3:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def reject_reason(host: str) -> str | None:
    if IPV4.match(host) or ":" in host:
        return "ip-literal"
    if host.endswith(LOCAL_SUFFIXES):
        return "local"
    if not HOSTNAME.match(host):
        return "not-a-hostname"
    return None


def is_infra(domain: str) -> bool:
    return any(domain == suffix or domain.endswith("." + suffix) for suffix in INFRA_SUFFIXES)


# ------------------------------------------------------------------------ main


def build(hosts, collapse: bool, keep: set[str], min_count: int) -> tuple[list[dict], dict]:
    totals: dict[str, int] = {}
    examples: dict[str, set[str]] = {}
    dropped = {"ip-literal": 0, "local": 0, "not-a-hostname": 0, "infra": 0, "below-min-count": 0}

    for host, weight in hosts:
        reason = reject_reason(host)
        if reason:
            dropped[reason] += weight
            continue
        domain = registrable(host) if collapse else host
        if is_infra(domain) and domain not in keep:
            dropped["infra"] += weight
            continue
        totals[domain] = totals.get(domain, 0) + weight
        examples.setdefault(domain, set()).add(host)

    ranked = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
    kept = []
    for domain, count in ranked:
        if count < min_count:
            dropped["below-min-count"] += count
            continue
        kept.append({"domain": domain, "queries": count, "hostnames": sorted(examples[domain])[:8]})
    return kept, dropped


def write_private(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        os.chmod(path, 0o600)   # an existing file keeps its old mode through O_CREAT
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Rank DNS query-log hostnames into enumerate.py input.")
    ap.add_argument("--source", choices=["api", "file"], default="file")
    ap.add_argument("--file", help="saved /control/stats or /control/querylog JSON")
    ap.add_argument("--base", default=DEFAULT_BASE, help=f"AdGuard base URL (default {DEFAULT_BASE})")
    ap.add_argument("--user", help="AdGuard user; prefer ADGUARD_USER")
    ap.add_argument("--password-file", help="file holding the password; prefer ADGUARD_PASS")
    ap.add_argument("--querylog", action="store_true", help="pull /control/querylog instead of /control/stats")
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--no-collapse", action="store_true", help="keep hostnames instead of registrable domains")
    ap.add_argument("--keep", action="append", default=[], help="domain to keep even if on the infra list")
    ap.add_argument("--min-count", type=int, default=1, help="drop domains seen fewer than N times")
    ap.add_argument("--limit", type=int, default=200, help="max domains to write (default 200)")
    ap.add_argument("--out", default="domains.txt", help="ranked domain list for enumerate.py --input")
    ap.add_argument("--candidates", default="candidates.json", help="ranked JSON with counts and hostnames")
    args = ap.parse_args()

    if args.source == "file" and not args.file:
        ap.error("--source file needs --file; AdGuard's UI exports nothing, so save the JSON response yourself:\n"
                 "  curl -s -u USER http://127.0.0.1:3000/control/stats > stats.json")

    payload = payload_from_args(args)
    hosts = iter_hostnames(payload)
    if not hosts:
        print("no hostnames in payload", file=sys.stderr)
        return 2

    kept, dropped = build(hosts, not args.no_collapse, set(args.keep), args.min_count)
    kept = kept[: args.limit]
    if not kept:
        print(f"nothing survived filtering: {dropped}", file=sys.stderr)
        return 2

    write_private(pathlib.Path(args.out), "\n".join(row["domain"] for row in kept) + "\n")
    write_private(
        pathlib.Path(args.candidates),
        json.dumps({"hostnames_seen": len(hosts), "dropped": dropped, "candidates": kept}, indent=2) + "\n",
    )

    print(f"{len(hosts)} hostname records -> {len(kept)} candidate domain(s)")
    for row in kept[:15]:
        print(f"  {row['queries']:>7}  {row['domain']}")
    if len(kept) > 15:
        print(f"  ... {len(kept) - 15} more in {args.candidates}")
    print(f"dropped: {', '.join(f'{k}={v}' for k, v in dropped.items() if v) or 'nothing'}")
    print(f"\nnext:\n  uv run python scripts/enumerate.py --input {args.out} --gpc --limit 60")
    print("\nBoth outputs are derived from browsing history. They are 0600 and gitignored; treat them as PII.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
