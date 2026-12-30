# dsrkit

**Track the statutory clock on your own data-deletion requests.** Enumerate the endpoints that
have to answer, file one request per endpoint, watch the 45-day deadlines, verify removal, and
produce an evidence pack that survives a regulator. Runs offline. Stdlib Python. No account, no
API key, no telemetry.

```
  21 states give you a right to delete. 1 state publishes a list of who to ask.
  Everyone else is left to enumerate the endpoints by hand.
```

## Pick your path before you type anything

- **California resident.** DROP exists: one free filing covers the ~625 registered brokers. File
  once at <https://consumer.drop.privacy.ca.gov/>, keep the 8-digit DROP ID, and import the
  registry as an address book for disputes and polling.
- **Everywhere else** — Colorado is this repo's worked example — there is no registry, no
  universal filing, and no shared intake standard. You file **per target**. The 45-day clock and
  the appeal path are the product; the broker list is a library you raid later, not a first pass.

The jurisdiction lives in the ledger (`subject.jurisdiction`) and every cite, deadline and
complaint basis is rendered from it. `init` has no default: a tool that silently assumes
California sends a California statutory cite, under your own name, to a Colorado controller.

## Start here: one ledger, one directory, in order

Every run artifact goes in **one** directory outside the repo. The canonical example is
`~/privacy-run/` (this is where the current ledger already lives). It sits outside the repository,
so `git add -A` cannot reach it, and every file the tools write there is created 0600.

```bash
cd ~/Work/dsrkit
export DSR=~/privacy-run
dsr() { python3 scripts/erasure.py --state "$DSR/erasure.json" "$@"; }
mkdir -p "$DSR/evidence"; chmod 700 "$DSR"
```

`dsr <subcommand> ...` works for every step below. It is a shell **function**, not a string
variable: zsh (the macOS default) does not word-split an unquoted variable, so
`E="python3 scripts/erasure.py"; $E status` fails with `no such file or directory`. Re-define the
function in each new shell, or put those two lines in `~/.zshrc`. `dsr status` is the one command
that tells you where you are.

### Step 0 — create the ledger (once)

```bash
dsr init --subject self --jurisdiction CO
```

It writes an empty identifier skeleton, 0600. If a ledger already exists, `init` refuses; do not
`--force` over one that has filings in it.

> `~/privacy-run/erasure.json` already exists and already holds 543 broker targets imported from
> the 2025 California registry, with their stated deletion URLs and contact emails. They are the
> library — see "Later: brokers" below. Nothing has been filed against them.

### Step 1 — put your identifiers in the file yourself

```bash
$EDITOR "$DSR/erasure.json"     # subject.identifiers: names, dob, zips, emails, phones
dsr identifiers --show           # masked sanity check
dsr status                       # "identifiers READY", or exactly what is missing
```

**Do not type your date of birth into a shell command.** `--names/--dob/--zips/--emails/--phones`
exist for scripted fills of non-PII, but a DOB typed at a prompt is in `~/.zsh_history` forever and
survives every later cleanup of the ledger. The ledger is the only place the identifiers belong.

Use every email, phone and ZIP you have held since roughly 2015, plus maiden/alternate names.
Brokers match on what they scraped, not on what you use today. Leave `maid`, `ctv_id` and `vin`
empty unless you are filing DROP in California — they are DROP profile fields, not part of a
per-controller request.

### Step 2 — preflight

```bash
dsr preflight
```

Blocks until name, DOB and ZIP exist, prints target coverage, and names the path you are on. For a
Colorado subject it ends with `READY - jurisdiction CO: no DROP. File per target.` — not a DROP
instruction you could never satisfy.

### Step 3 — cut the join keys (browser work, before you file)

GPC on in every browser; **delete** (not reset) mobile advertising IDs; one email alias per
service. A deletion pass that leaves a global hashed-email key alive buys one clean quarter, not a
clean record. Endpoints and device controls: `references/tracking-scrub.md`.

### Step 4 — add the targets you actually have accounts with

Five to ten is a first day. The bank, the insurer, the cloud, the gym, the two apps that know your
address — where the data really is and a receipt comes back in days.

```bash
dsr targets add --id chase --name "Chase" --class controller \
    --portal https://chase.example/privacy-request --email privacy@chase.com   # replace with their page
dsr targets list
```

`--portal` is where the request form lives; `--email` is the fallback channel. A portal URL you
got from a third-party list is a lead, not an endpoint — read the host before filing, because
filing sends your name, DOB and ZIP wherever that host really is.

### Step 5 — file, one target at a time

```bash
dsr file --target chase --method portal          # dry run: packet, identifiers, deadlines, cites
# submit in the portal using that packet; save the confirmation number and a screenshot
dsr file --target chase --method portal --execute --attest self --receipt "TICKET-1234"
```

`--execute` **records** the filing; it never submits a form for you. Without `--receipt` it
refuses, because a filing without a receipt has no clock and no proof. For a written request,
`--method email` prints the same packet (destination = the target's privacy address); send the
message body from `templates/request-email-co.md` for a Colorado subject (`request-email.md` for
California — the cites are not interchangeable), fill the placeholders from the packet, then record
it with the message ID as the receipt.

### Step 6 — daily (30 seconds): the clock

```bash
dsr clock        # day count, acknowledgment due, response due, days left, OVERDUE
dsr status       # coverage, unfiled targets, the single next action
```

### Step 7 — weekly: record what the target says

```bash
dsr poll --target chase --status in_progress --note "portal: processing" --evidence shot.png
```

Use the target's own words; a status read is cheap, a support ticket is not. `denied` closes the
row *and* starts a second clock, so file the appeal the same day as its own request:

```bash
dsr file --target chase --method portal --execute --attest self --receipt "<appeal id>" \
    --notes "appeal of TICKET-1234"
```

Colorado gives the controller 45 days to answer an appeal, extendable by 60 (C.R.S.
§6-1-1306(3)). Keeping the appeal as its own row is the only way that deadline stays tracked.

### Step 8 — after the deadline: verify

```bash
dsr verify --target chase --probe "public people-search lookup: 0 results" \
    --result removed --independent --evidence "$DSR/evidence/chase-2026-12-20.png"
```

Three tiers, and only the third is proof: a receipt, the target's own record, and a fresh
observation from outside the request path. `verify` refuses a row whose status is `denied`, because
a pack that says `status: denied` beside `tier 3: removed` is worse than no pack.

### Step 9 — package

```bash
dsr report --out "$DSR/evidence-pack.md"
```

Subject and basis, per-target timeline, receipts, polls, verifications, overdue items with your
state's cites, complaint-ready summary. Written 0600; it contains your name, DOB and receipts.

## What a first day looks like

| Time | Step |
|---|---|
| 15 min | `init`, fill identifiers in `$EDITOR`, `identifiers --show`, `preflight` |
| 20 min | GPC on, ad IDs deleted, aliases sorted (`references/tracking-scrub.md`) |
| 10 min | add 5–10 controller targets you hold accounts with |
| 2–10 min each | dry run → submit → `--execute --receipt` |
| 1 min | `clock`, then `status` tomorrow |

The 45-day clock starts per filing, not when you finish the list. Filing five today beats
enumerating five hundred.

## What it does

| Tool | Job |
|---|---|
| `scripts/erasure.py` | The ledger: targets, filings, receipts, statutory deadlines, poll history, verification observations, evidence pack. `status` is the daily driver |
| `scripts/enumerate.py` | Finds a company's privacy-request intake with no registry: probes policy paths, fingerprints the DSR vendor, extracts the intake link, grades the result |
| `scripts/ingest.py` | Turns your own DNS query log (AdGuard Home API or a saved JSON response) into a ranked, de-noised candidate list for `enumerate.py` — because the honest enumeration source is what your devices actually contacted |

All three are stdlib-only Python 3.9+. No install step. `scripts/erasure.py selftest` passes 15/15
on 3.9.6 and 3.13.12; the pytest suite runs in the dev venv (3.13).

## Development (uv)

Working *on* the repo uses uv; working *with* the repo still needs nothing but a Python. The two are
kept separate on purpose: `dependencies = []` in `pyproject.toml`, and a test asserts that nothing
under `scripts/` imports outside the standard library. That is what keeps
`scp scripts/erasure.py timlab:` a complete deployment.

```bash
uv sync                  # creates .venv from uv.lock (pytest + ruff, no runtime deps)
uv run pytest            # 49 tests, ~0.1s
uv run ruff check .      # lint gate
uv run python scripts/erasure.py selftest
uv run --python 3.9 --no-project python scripts/erasure.py selftest   # prove the 3.9 floor
```

`uv.lock` is committed. `.python-version` pins 3.13 for development — the same major as Debian 13
trixie, which is where this is meant to run unattended.

## Later: brokers (the part everyone starts with, wrongly)

California has DROP. Oregon and Texas publish files a program cannot read cleanly, and everywhere
else the enumeration is hand-built. Rather than rebuild that,
[gary23w/f-ck_data_brokers](https://github.com/gary23w/f-ck_data_brokers) (MIT) maintains a
normalised list of all three registries plus brokers on none of them, cross-checked against each
company's own privacy page:

```bash
base=https://raw.githubusercontent.com/gary23w/f-ck_data_brokers/main
curl -sSLo brokers.json       "$base/brokers.json"
curl -sSLo more_brokers.json  "$base/more_brokers.json"
dsr targets import --fdb brokers.json --corrections more_brokers.json
```

Measured against that list on 2026-12-02: 1,647 raw entries are 892 companies (the same company
files in three states under three capitalisations), of which 625 are on the California registry,
206 are brokers on no California list, and 61 are platforms — imported as `controller`, because
Adobe is not a data broker. 828 carry a request URL, 826 an email.

Three corrections come with the list and are applied on import: `same_as` (a second registration of
one company), `left_out` (closed, or shown by its own pages not to trade personal data), and
`dead`/`found` (a registry address that bounces, and the address the company publishes instead).
The file is imported, never fetched: `erasure.py` makes no network call.

Outside California this import creates one filing per company, so it is a **library**: use it for
the people-search sites that turn up a profile with your name on it, not as a first-day list. A
543-row ledger nobody can service is worse than five filings with receipts.

California residents get one extra step: file at <https://consumer.drop.privacy.ca.gov/>, keep the
8-digit DROP ID, add it as a single target (`--class broker --portal` the DROP site, `--method
api`), and poll it with DROP's own vocabulary. Read `references/legal-clock.md` first:
`Opted-out` does **not** mean deleted, and status can lag up to 90 days.

## Discovery from your own resolver (optional)

`domains.txt` is the input nobody has. The honest version is not a listicle of "top data brokers"
but the domains your own devices actually contacted — and a resolver already in front of the
network has that list, dated and complete.

This is **optional**. If you do not run AdGuard Home (or any resolver with a query log), skip it
entirely: write `domains.txt` by hand from your account list or your browser history and pass it to
`enumerate.py` directly. Most people are in that group, and the enumeration is not worse for it —
it is just shorter.

`ingest.py` reads AdGuard Home's API (`/control/stats`, or `/control/querylog` with `--querylog`) or
a saved copy of either response, collapses hostnames to registrable domains, drops CDN/telemetry
edges and local names, ranks by query volume, and writes a 0600 `domains.txt` plus `candidates.json`:

```bash
# no credentials at all: a response you saved yourself (curl prompts for the AdGuard password)
curl -s -u USER http://127.0.0.1:3000/control/stats > stats.json
python3 scripts/ingest.py --source file --file stats.json --min-count 3
python3 scripts/enumerate.py --input domains.txt --gpc --limit 60

# or read-only API, credentials from the environment or a 0600 file -- never the command line
export ADGUARD_USER=dsrkit ADGUARD_PASS="$(cat ~/.config/dsrkit/adguard.pass)"
python3 scripts/ingest.py --source api --base http://127.0.0.1:3000 --min-count 3
```

AdGuard Home has no read-only role — any API account is an admin — so give the timer its own
account and a 0600 password file rather than reusing the one you log in with. `--user` and
`--password-file` are accepted; the environment is preferred so the value never lands in `ps`.

Two limits, stated plainly:

- A resolver log is the **union of every device's** traffic, not per-person attribution, and a
  shared resolver attributes everything to the router unless each client resolves directly.
- A domain is a **lead, not a finding**. Four typical consumer domains probed on 2026-11-30 gave
  two with a named intake. Budget "hundreds of domains in, tens of targets out", about 11 seconds
  per domain at the default delay (eleven paths, one second apart).

## What it will not do

- **It does not submit forms for you.** It prints the packet and records the receipt you come back
  with. Automated form-filling across third-party portals is a terms-of-service and CFAA problem,
  and DROP's own terms prohibit commercial exploitation of access.
- **It is not legal advice.** It cites statutes and does arithmetic. Read the cite before you quote
  it.
- **It does not file for anyone but you.** Requests for another person require their authorization
  (`templates/authorization-letter.md`); a request for a stranger is not a privacy request.
- **It does not promise money.** There is no private right of action for a missed deletion in any
  of these statutes. Your lever is a dated packet plus a regulator complaint.

## Design rules

1. **Dry run is the default.** Nothing is recorded as filed without `--execute --attest`.
2. **The ledger never holds secrets.** Identifiers only; API key prefixes only.
3. **No network in the ledger tool.** `erasure.py` makes zero network calls, enforced by a test.
   `enumerate.py` makes exactly one GET per policy path, on domains you name, with a delay.
4. **A receipt is not a deletion.** Three verification tiers; only independent re-observation counts.
5. **The artifact is the product.** Dates, receipts, quotes, and URLs. Not a score.

## Privacy of the tool itself

Your ledger contains your name, date of birth, ZIP, email and phone in plain text. That is
deliberate: it is the minimum identifier set a controller needs, and it must not be encrypted
behind something you can lose. The ledger, the evidence pack and `enumerated.json` are all created
0600 (owner-only, at `open()` time rather than via a later `chmod`), and `.gitignore` excludes
`ledger*.json`, `*.evidence/`, `evidence-*`, `enumerated*.json`, `candidates*.json` and
`domains.txt` so an accidental `git add -A` cannot publish your identity.

**Do not type your date of birth into a shell command.** `init` writes an empty identifier skeleton
for exactly this reason — edit the ledger in an editor and let the shell history stay clean.

## Status

`v0.1.0` — the ledger, deadline arithmetic and evidence pack are exercised end to end. Deadlines
and statutory cites are jurisdiction-aware: a Colorado filing gets Colorado cites, no California
acknowledgment date, and no DROP cycle. The enumerator has been run against nine live domains and
produces usable output, with the failures it should have: bot walls return `NO-POLICY` rather than
pretending.

**Known gaps, honestly:** Colorado's appeal clock (a second 45-day track, plus 60) is not modelled
as a deadline — file the appeal as its own request and the ordinary 45-day clock applies to it;
DSR vendor fingerprints are heuristic; no state other than CA and CO has a worked request
template; `ingest.py` is exercised against both documented AdGuard payload shapes with saved
fixtures, not against a live resolver — the network path is a single authenticated GET and is
untested here. The test suite is 49 pytest cases over date arithmetic, jurisdiction guards,
de-duplication of three registries, filtering, the 0600 write modes, the next-action logic and the
stdlib-only rule; `enumerate.py` is exercised by hand against live domains.

## Contributing

Highest-value contributions, in order:

1. **Per-state request templates** — the statutory cites and the clock for one state, with a source
   URL. There are ~19 states without one.
2. **The appeal track** — a second deadline pair (`appeal_due`, `appeal_response_due`) in
   `request_deadlines()`, with the state's own numbers.
3. **DSR vendor fingerprints** — a real portal URL observed in the wild beats a guessed substring.
4. **Probe paths** — a country/industry variant that finds intakes the current eleven paths miss.

Please include the URL and the date you observed it. This repo prefers a dated fact to a plausible
one.

## Licence

Apache-2.0. See `LICENSE`.

## Files

- `scripts/erasure.py` — ledger, deadlines, verification, report, `status`
- `scripts/enumerate.py` — intake discovery for states with no registry
- `scripts/ingest.py` — your own resolver's query log → ranked candidate domains
- `references/legal-clock.md` — statutes, clocks, penalties, exemptions, per-state table
- `references/endpoint-catalog.md` — discovery mechanics, DSR vendor fingerprints, DROP/Broker API
- `references/non-california-states.md` — the no-DROP path, Colorado worked example
- `references/tracking-scrub.md` — cut the join keys so deleted data is not re-acquired
- `references/verification-playbook.md` — evidence tiers, probe recipes, false positives
- `references/escalation-and-templates.md` — complaint routes and letter templates
- `references/model-layer.md` — the optional local-model seam, and why it is optional
- `templates/request-email-co.md` — Colorado deletion email (C.R.S. §6-1-1306 cites)
- `templates/request-email.md` — California deletion email (CCPA cites)
- `templates/authorization-letter.md` — §7063 authorized-agent permission
