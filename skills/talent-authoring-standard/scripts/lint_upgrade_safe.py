#!/usr/bin/env python3
"""Talent build-time lint — upgrade-safety (D53) + lean-authoring (D57).

A Talent bundle is FULLY REPLACED on every converge/update-talents and is loaded by
a small runtime model whose context fills with every body it `skill_view`s, so it
must (a) carry ZERO per-tenant state, (b) keep `SKILL.md` lean with detail in
`references/`, and (c) only ever run commands that DON'T trip Hermes' runtime
approval gate. This static lint FAILS a bundle that:

UPGRADE-SAFETY (D53 — applies to every bundle):
  1. ships a tenant-state / data-plane artifact (``*.db``, ``profile.yaml``,
     ``.bundle_lang``, ``memory.md``, ``USER.md``, ``sessions.json``) inside the
     bundle — those belong in ``~/.hermes/data/<bot>/`` (D34), never delivered;
  2. embeds a secret (a bot-token-shaped string, an ``sk-`` key, an api-key literal);
  3. hardcodes a Telegram chat/user id in a routing/config ASSIGNMENT — ids are
     resolved at runtime from ``channel_directory.json``, never baked (check 5/D53).

LEAN-AUTHORING (D57 — sharp index, lean bodies, declared/approval-clean commands):
  4. a ``SKILL.md`` ``description`` over 60 chars — the cached skill index truncates
     it to 57+"…" (hermes ``skill_utils.extract_skill_description``), so anything
     past 60 never reaches the router that the model self-selects on; keep it sharp;
  5. a ``SKILL.md`` body over 20,000 chars — native authoring says split into
     ``references/`` past ~20k (and the hard cap is 100k); a fat body sits in context
     on every load (the food-tracker loop, D57);
  6. (Talent only — a bundle with ``required_artifacts.yaml``) a delivered command
     (in ``SKILL.md`` / ``references/*.md``) that would trip the runtime APPROVAL
     gate: improvised code via ``python -c``/``-e``/heredoc, a ``bash -c`` one-off,
     a ``curl | sh`` pipe, an unguarded ``DELETE``/``DROP``/``TRUNCATE`` — a Talent
     Talent must use DECLARED scripts (``python3 scripts/x.py``, ``sqlite3 db <
     scripts/init.sql``) so first-run never stalls on "Command Approval Required";
  7. (Talent only) an inline ``CREATE TABLE`` in any ``.md`` — the schema lives in
     ONE executable place (``scripts/*.sql``); ``.md`` documents columns, never DDL;
  8. (Talent only) a ``## First-run setup`` section inside a ``SKILL.md`` body — it
     belongs in ``references/first-run.md`` (pulled only when selfcheck = NOT-READY);
  9. (Talent only) a ``required_artifacts.yaml`` with no ``agent-profile.yaml`` — a
     publishable Talent declares its persona/routing profile.

PUBLISHED-COPY HYGIENE (Talent only — a Talent ships to tenants AND reads publicly in
the open catalog repo, so internal build refs are a leak):
 10. an internal-build artifact in ANY bundle file (incl. comments/docstrings): a
     decision ref ``Dnn`` (e.g. ``D30``), the internal product name ``HermesHost``,
     or internal lifecycle jargon (``M-Pilot`` / ``infra-proof`` / ``golden image``).
     Ship plain English; the "why" belongs in Oteny's private design docs, never in a
     bundle. A line carrying ``lint-ok:`` is an explicit, reviewed exception (use sparingly).
     NOTE: ``stub``/``baked`` are deliberately NOT banned — ``stubbed`` is the real
     selfcheck graceful-degrade contract (a code key) and ``baked`` is a valid
     ``delivery:`` value and ordinary food prose; a *stale tool claim* (a tool called
     absent that is in fact live in the fleet registry) is caught by the registry
     check that ships with the ``hh.tool`` index, not by a blunt word ban.

VERSIONING & MIGRATION SHAPE (Talent only — upgrade coherence):
 11. ``agent-profile.yaml`` carries a valid semver ``version:`` (MAJOR.MINOR.PATCH) — a
     label over the delivered commit, bumped on every change. (Stdlib regex; always runs.)
 12. a ``migrations.yaml`` (present only for a Talent with mutable live state) is
     well-shaped: a ``migrations:`` LIST, each entry a unique ``id`` with ``kind`` ∈
     {``sql``, ``checklist``}; a ``sql`` kind has a non-empty ``sql`` body, a
     ``checklist`` kind a ``ref``; sql migrations require a top-level ``db:``. (Structural
     check needs PyYAML — CI installs it; skipped where absent.) The CROSS-version rules (a
     new migration forces a MINOR/MAJOR bump; a shipped id is never renamed/renumbered)
     need prior state and live in ``check_upgrade_coherence()`` (run in CI / at delivery,
     and exposed on the CLI via ``--against <prior_bundle_dir>``).

NEUTRALIZE SAFETY (Talent only — a clone of real state must not fire a live action, P4):
 13. a Talent with an OUTBOUND action — it declares required cron jobs (a ``cron`` artifact
     with a non-empty ``jobs:`` list, e.g. a scheduled DM) or a named ``connections:`` entry
     in ``agent-profile.yaml`` (an odoo or portal bind) — MUST ship a ``neutralize.yaml``,
     and it must be well-shaped: a ``steps:`` LIST, each a unique ``id`` with ``kind`` ∈
     {``sql``, ``crons``, ``checklist``}; a ``crons`` step lists jobs to ``disable:`` and
     between them they cover EVERY declared required cron (else a clone would still fire the
     uncovered one); a ``sql`` step has a non-empty ``sql`` body. (Needs PyYAML; CI installs
     it.) Without it, a disposable clone of a real tenant inherits live crons/connections and DMs
     the real owner or files a real form — the whole point of P4's fail-closed gate.

SCHEDULED-CRON COST POLICY (Talent only — a recurring cron is the fleet's biggest cost
footgun; an unbounded or costly-persona reminder loop drained ~20-28% of a pilot owner's
spend):
 14. every REQUIRED cron (the always-on ``jobs:`` schedule) carries a cost policy in
     ``agent-profile.yaml`` ``crons:`` — a ``model:`` and a positive ``max_turns:`` (an
     unbounded cron turn can loop and drain credits) — and a daily-or-more job pinned ABOVE
     the cheap ``lite`` tier ships a written ``model_justification:`` (default to ``lite``;
     justify anything above it). The ``crons:`` names must match the required job names (a
     typo'd policy never binds). (Needs PyYAML; CI installs it.) ``max_turns`` is declared +
     linted here even though a per-cron cap is only EMITTED to the scheduler once a deployed
     Hermes honors it — the authoring gate is the enforcement point until then.
 15. A Talent that declares a hardware need — ``requires: {substrate, min_tier}`` — keeps the
     two consistent: ``substrate`` ∈ {vm, container}, ``min_tier`` ∈ {lite, power, max}, and a
     ``substrate: vm`` need names ``min_tier: max`` (the cheapest tier that provides a dedicated
     VM, D204). The Talent declares a CAPABILITY, never a raw customer tier as its contract; the
     platform resolves the tier (storefront gate + runtime self-gate). (Needs PyYAML.)
 18. UV RUNTIME LOCK — a Talent whose tenant scripts import a third-party module (not
     stdlib, not a same-bundle module, not a sibling catalog Talent's ``scripts/*.py``, not
     the platform-baked ``yaml``) MUST ship ``pyproject.toml`` + ``uv.lock`` (+
     ``.python-version``). A deliberate import of a sibling bundle's published module (e.g.
     odoo-community's shared JSON-2 wire) ships inside this reviewed catalog and is not an
     unvetted dependency, so it does not trigger this check. When ``uv`` is on PATH,
     ``uv lock --check`` must pass. Authors invoke feature scripts via ``talent-run`` /
     ``uv run --project``; readiness scripts stay on bare ``python3`` (stdlib only).
 16. PER-TASK MODEL ESCALATION — ``task_escalations:`` is an OPTIONAL list mapping a named,
     fabrication-prone TASK (inside this Talent) to a stronger model, applied only WHILE the
     task runs (never a Talent-wide floor). Each entry is shape-checked: a ``task`` slug, a
     ``model_tier`` ∈ {builder} (v1 narrowing — a stronger model that is never automatic is out
     of scope), a required ``model_tier_reason`` (why the task needs it), and a non-empty
     ``skills`` list naming skills THIS bundle ships (the marker the task rides). Unlike the
     bundle-wide ``model_tier`` floor, task escalation is ALLOWED on ``delivery: baked`` bundles
     — it never raises the fleet's base persona. Its abuse is FLOOR-SMUGGLING: a declaration set
     covering EVERY skill in the bundle escalates the whole Talent by another name → FAIL (use a
     ``model_tier`` floor for a bundle-wide need). (Needs PyYAML; CI installs it.)

TALENT_RUN HELPERS (Talent only — the scoped runner's enum is the lock, D389):
 21. a Talent that lists the ``talent_run`` toolset ships the helpers the model may start
     under ``talent_run.helpers``: each a path relative to the Talent root, with no ``..``
     segment, naming a file in the bundle. An empty list, a ``talent_run:`` block without
     the toolset name, or the reverse, is a finding. (Needs PyYAML; CI installs it.)

NAMED CONNECTIONS + THE READINESS GATE (every bundle — an infra default that declares
``connections:`` sets the map for the WHOLE bot, so a silent skip there costs most):
 20. every ``connections:`` entry in ``agent-profile.yaml`` declares a ``kind`` the platform
     can parse (``odoo`` / ``odoo_json2`` / ``portal`` / ``saas``) — an unknown kind is
     SKIPPED IN SILENCE, so the Talent would ship, load and answer with a seam it never got.
     A ``kind: saas`` entry (a third-party account the OWNER grants) additionally names a
     ``provider:`` code and a non-empty ``env:`` map, and every binding in that map obeys
     the rules the registry itself enforces at grant time: an ``UPPER_SNAKE_CASE`` variable
     that is not a managed platform name (the ``OTENY_CONN_`` namespace is the one
     carve-out), a lower-snake-case payload field, and NEVER ``refresh_token`` /
     ``authorization_code`` / ``pkce_verifier`` (a box receives the access token and nothing
     else). Two connections may not bind one variable — the registry holds one slot per
     (tenant, variable) and refuses the second. ``required: true`` must be paired with a
     ``kind: connection`` artifact in ``required_artifacts.yaml`` covering the same
     variables, else the readiness gate never fires and the Talent reports READY with no
     credential; the reverse drift (an artifact naming a connection nothing declares) fails
     too. ``required: true`` on a ``delivery: baked`` bundle fails outright — a baked
     bundle ships to EVERY box, so it would put the whole fleet NOT-READY on an account
     nobody asked for. Finally, a delivered script that READS a credential-shaped variable
     (``*_TOKEN`` / ``*_API_KEY`` / ``*_SECRET`` / ``*_PASSWORD`` / ``*_PAT`` /
     ``*_CREDENTIAL``) must have some connection binding it —
     an undeclared read reaches the tenant as an unset variable and a ``KeyError`` that
     names no account. (Needs PyYAML; CI installs it.) Author guide:
     ``references/connections.md``.
 21. (Talent only) a delivered ``.md`` line that tells the bot to collect a
     password or other secret in chat (``send it here``, ``paste it in chat``,
     ``I will not repeat it``). A prohibition line (never / do not) is
     guidance. The owner sets a secret on the secure intake link.

SOFT (non-blocking — surfaced as ``WARN``, never FAILs the gate, ``checklist_warnings``):
  the checklist-first bar (D85, the airline-pilot rule). Every Oteny skill the weak
  Flash tier runs — a sold **Talent** OR a non-Talent **infra-default** skill it uses
  day to day — is authored as a verifiable do-list, not prose. Warn a skill whose
  SKILL.md set shows no dispatch/checklist SHAPE (a triage, a skill-map table, or a
  numbered protocol), and (Talent only) no negative safety guardrail. Harden to FAIL
  once the shape is crisply assertable across every shipped bundle.

This is a BUILD-TIME gate over OUR catalog (CI / the offline suite is the gate; the
deployer also lints the delivery set before shipping). Run before shipping/baking.

Usage:
    python3 lint_upgrade_safe.py <bundle_dir> [<bundle_dir> ...] [--json]
Exits non-zero if any bundle has a violation.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # the migration-SHAPE structural check needs PyYAML (CI installs it);
    yaml = None      # everything else — including the version check — is stdlib.

# Platform-baked into system python3 (not a Talent-lock concern). Readiness scripts may
# import these; feature scripts that need other third-party libs MUST ship uv.lock.
# Modules the platform puts on a helper's path: the baked ``yaml``, and the page
# client ``hh_browser`` that ``talent_run`` hands a helper during a browser turn.
_PLATFORM_PYTHON_MODULES = frozenset({"yaml", "hh_browser"})

# Per-tenant state / data-plane artifacts that must NEVER ship in a delivered bundle.
_STATE_GLOBS = (
    "*.db", "*.sqlite", "*.sqlite3", "profile.yaml", ".bundle_lang",
    "memory.md", "USER.md", "sessions.json",
)
_TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".py", ".txt", ".json", ".toml", ".sh", ".cfg",
                  ".template"}  # *.md.template / *.yaml.template ship too — scan them for leaks
_SKIP_DIRS = {"__pycache__", ".git"}

_SECRET_PATTERNS = [
    (re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"), "telegram-bot-token-shaped string"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "sk- API key"),
    (re.compile(r'(?i)\bapi[_-]?key\s*[:=]\s*["\'][^"\']{16,}["\']'), "hardcoded api key"),
]
# A Telegram id (≥6 digits) baked into a routing/config assignment (key : value or
# key = value). Prose mentions of the field name (comments) are skipped by the caller.
_ID_ASSIGN = re.compile(
    r"(?i)\b(channel_chat_id|chat_id|user_id|owner_telegram\w*|allowed_users|"
    r"allowed_chats|home_channel|telegram_bot_token|telegram_allowed\w*|telegram_group\w*)"
    r'\b\s*[:=]\s*["\']?[+-]?\d{6,}'
)

# D57 lean-authoring thresholds.
_DESC_MAX = 60          # hermes skill_utils truncates a description past 60 chars
_BODY_MAX = 20_000      # native "split into references/ past ~20k" rule
_BODY_HARD_MAX = 100_000  # native MAX_SKILL_CONTENT_CHARS

# Commands a delivered Talent must NOT tell the agent to run, because they trip
# Hermes' runtime approval gate (tools/approval.py DANGEROUS_PATTERNS) — a Talent
# bot then stalls on "Command Approval Required" instead of self-bootstrapping
# (D57). The fix is always a DECLARED script. Mirrors the gate's own regexes so the
# lint flags exactly what would stall (declared `python3 scripts/x.py`, `sqlite3 db
# < x.sql`, `bash scripts/x.sh` and guarded `DELETE … WHERE` are clean).
_APPROVAL_TRIPWIRES = [
    (re.compile(r"\b(python[23]?|perl|ruby|node)\s+-[ec]\b"),
     "improvised code via -e/-c (use a declared script: python3 scripts/x.py)"),
    (re.compile(r"\b(python[23]?|perl|ruby|node)\s+<<"),
     "improvised code via heredoc (use a declared script)"),
    (re.compile(r"\b(bash|sh|zsh|ksh)\s+-[^\s]*c(\s|$)"),
     "shell -c one-off (use a declared script: bash scripts/x.sh)"),
    (re.compile(r"\b(curl|wget)\b.*\|\s*(?:[/\w]*/)?(?:ba)?sh\b"),
     "pipes remote content to a shell"),
    (re.compile(r"\bDELETE\s+FROM\b(?![^\n]*\bWHERE\b)"),
     "unguarded SQL DELETE (add a WHERE, or use a declared reset script)"),
    (re.compile(r"\bDROP\s+(TABLE|DATABASE)\b"), "SQL DROP"),
    (re.compile(r"\bTRUNCATE\s+(TABLE)?\s*\w"), "SQL TRUNCATE"),
]
_CREATE_TABLE = re.compile(r"(?i)\bCREATE\s+TABLE\b")
_FIRSTRUN_HEADING = re.compile(r"(?im)^#{1,6}\s+.*first-run setup")
# A delimited fenced-code body is where the agent copies commands from; but flagging
# only fences is brittle, so we scan whole lines and skip obvious prose (a markdown
# table cell describing the anti-pattern, or a comment) — see _is_prose_line.

# Soft checklist-first signals (D85, the airline-pilot bar). Vocabulary-INDEPENDENT on
# purpose: Flatbelly says "triage", Stocks says "Skill map" + numbered "Operating
# rules" — both comply, neither shares a keyword. So we assert the SHAPE (a triage, a
# skill-map dispatch row, or a numbered protocol), never a literal word or filename (a
# `checklists.md` requirement would false-positive Stocks). Negative-guardrail presence
# is Talent-only: a user-facing Talent states its prohibitions in prose, but a
# mechanical infra skill (index-reconciler) keeps its safety in code and is exempt.
_TRIAGE = re.compile(r"(?i)\btriage\b")
_DISPATCH_ROW = re.compile(r"(?im)^\s*\|[^\n]*\bload\b[^\n]*\|")  # a "… | Load |" routing-table row
_ORDERED_ITEM = re.compile(r"(?m)^\s{0,3}\d+\.\s")               # a markdown ordered-list item
_NEGATIVE = re.compile(r"(?i)\b(never|don'?t|do not|must not|avoid)\b")

# (10) Published-copy hygiene — internal-build artifacts that must never appear in a
# PUBLISHED Talent (it ships to a tenant AND reads publicly in the open catalog repo).
# Scanned over ALL lines incl. comments/docstrings (a `# … (D34)` ref or a "HermesHost"
# docstring is exactly the leak). Talent-only: the author-tier bundles (the standard,
# the how-to) legitimately name these patterns, and this rules file lives in one of
# them — so it never lints itself. A line carrying `lint-ok:` is a reviewed exception.
_INTERNAL_ARTIFACTS = [
    (re.compile(r"\bD\d{2,3}\b"), "internal decision ref (Dnn) — drop it; state the rule in plain English"),
    (re.compile(r"HermesHost"), "internal product name 'HermesHost' (say 'Oteny' / 'your bot')"),
    (re.compile(r"(?i)\bM-?Pilot\b"), "internal milestone name 'M-Pilot'"),
    (re.compile(r"(?i)\binfra-?proof\b"), "internal jargon 'infra-proof'"),
    (re.compile(r"(?i)\bgolden[- ]image\b"), "internal infra term 'golden image'"),
]
_LINT_OK = "lint-ok"

# A Talent that collects a password in chat (hh00538). A prohibition line
# ("never …") is guidance. A line that tells the bot to collect the secret
# in chat is a FAIL.
_CHAT_SECRET_SOLICIT = re.compile(
    r"(?i)("
    r"send it here|paste it here|type it here|"
    r"send it in (this )?chat|paste it in (this )?chat|"
    r"won'?t repeat it|will not repeat it"
    r")"
)


def _read_description(skill_md_text: str) -> str | None:
    """Extract the frontmatter ``description`` (single-line, quote-stripped), or None.

    Stdlib only (the lint stays import-light): grab the first ``---``…``---`` block
    and the ``description:`` line within it. Our bundles use single-line quoted
    descriptions, which is exactly what the cached index reads.
    """
    if not skill_md_text.startswith("---"):
        return None
    end = skill_md_text.find("\n---", 3)
    fm = skill_md_text[3:end] if end != -1 else skill_md_text[3:]
    m = re.search(r"(?m)^description:\s*(.+?)\s*$", fm)
    if not m:
        return None
    return m.group(1).strip().strip("'").strip('"').strip()


# --------------------------------------------------------------------------- #
# versioning + migration shape (checks 11/12) + cross-version coherence         #
# --------------------------------------------------------------------------- #
_SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.\-]+)?$")
_PROFILE_VERSION = re.compile(r"(?m)^version:\s*(.+?)\s*$")


def read_profile_version(bundle: Path) -> str | None:
    """The Talent's semver from ``agent-profile.yaml`` (stdlib regex), or None."""
    prof = bundle / "agent-profile.yaml"
    if not prof.is_file():
        return None
    m = _PROFILE_VERSION.search(prof.read_text(errors="ignore"))
    if not m:
        return None
    raw = m.group(1).strip()
    raw = re.split(r"\s+#", raw, maxsplit=1)[0].strip()   # drop an inline YAML comment
    return raw.strip("'").strip('"')


def migration_ids(bundle: Path) -> list[str]:
    """Declared migration ids, in order ([] if no migrations.yaml / PyYAML absent)."""
    mig = bundle / "migrations.yaml"
    if yaml is None or not mig.is_file():
        return []
    try:
        data = yaml.safe_load(mig.read_text()) or {}
    except yaml.YAMLError:
        return []
    return [m.get("id") for m in data.get("migrations", [])
            if isinstance(m, dict) and m.get("id")]


def _version_findings(bundle: Path) -> list[str]:
    v = read_profile_version(bundle)
    if v is None:
        return ["agent-profile.yaml has no `version:` — a publishable Talent carries a "
                "semver (a label over the delivered commit; bump it on every change)"]
    if not _SEMVER.match(v):
        return [f"agent-profile.yaml version '{v}' is not valid semver (MAJOR.MINOR.PATCH)"]
    return []


def _migration_shape_findings(bundle: Path) -> list[str]:
    mig = bundle / "migrations.yaml"
    if not mig.is_file():
        return []          # migrations are optional (only mutable-state Talents need them)
    if yaml is None:
        return []          # the structural check needs PyYAML; CI installs it, so it runs there
    try:
        data = yaml.safe_load(mig.read_text()) or {}
    except yaml.YAMLError as e:
        return [f"migrations.yaml does not parse: {e}"]
    migs = data.get("migrations")
    if not isinstance(migs, list):
        return ["migrations.yaml has no `migrations:` list"]
    out: list[str] = []
    seen: set[str] = set()
    has_sql = False
    for i, m in enumerate(migs):
        if not isinstance(m, dict) or not m.get("id"):
            out.append(f"migrations[{i}] has no `id`")
            continue
        mid = m["id"]
        if mid in seen:
            out.append(f"migrations.yaml duplicate id '{mid}'")
        seen.add(mid)
        kind = m.get("kind")
        if kind not in ("sql", "checklist"):
            out.append(f"migration '{mid}': kind must be 'sql' or 'checklist' (got {kind!r})")
        elif kind == "sql":
            has_sql = True
            if not str(m.get("sql") or "").strip():
                out.append(f"migration '{mid}': kind sql but no `sql` body")
        elif kind == "checklist" and not m.get("ref"):
            out.append(f"migration '{mid}': kind checklist but no `ref` to references/migrations.md")
    if has_sql and not data.get("db"):
        out.append("migrations.yaml has sql migrations but no top-level `db:` (the runner "
                   "can't locate the db to apply them)")
    return out


# (14) Scheduled-cron cost policy. Persona cost ladder (cheapest first) — a daily-or-more
# cron pinned above the cheap `lite` tier is the recurring-cost footgun (an unpinned or
# costly-persona reminder loop drained ~20-28% of a pilot owner's spend). `lite` is the
# floor; anything above it on a daily+ schedule must be justified in writing.
_PERSONA_RANK = {"lite": 0, "assistant": 1, "researcher": 2, "builder": 2}
_DAILY_OR_MORE = {"minutely", "hourly", "daily"}   # frequency tokens that fire >= daily


def required_cron_jobs(bundle: Path) -> list[str]:
    """Declared REQUIRED cron job names (the ``cron`` artifact's ``jobs:`` list) — the
    outbound DM schedule a clone must NOT inherit. [] if no required_artifacts / PyYAML
    absent / no cron artifact. Gated jobs (only live if the owner opts in) are not
    *required*, so they don't force a neutralize.yaml — they are caught by the clone
    path's universal cron-disable + the boot canary."""
    man = bundle / "required_artifacts.yaml"
    if yaml is None or not man.is_file():
        return []
    try:
        data = yaml.safe_load(man.read_text()) or {}
    except yaml.YAMLError:
        return []
    for a in data.get("artifacts", []):
        if isinstance(a, dict) and a.get("kind") == "cron":
            return [j for j in (a.get("jobs") or []) if j]
    return []


def _has_external_seam(bundle: Path) -> bool:
    """True if the Talent declares outbound connections in agent-profile.yaml (odoo or portal).
    A clone must repoint binds at staging, so the Talent must ship neutralize.yaml. Detection
    is explicit ``connections:`` (any entry) or legacy ``seam:`` — never a guess — so a
    self-contained Talent (flatbelly owns its own db) is not falsely flagged."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return False
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return False
    if data.get("seam"):
        return True
    conns = data.get("connections")
    return isinstance(conns, dict) and bool(conns)


# Check 15 — the hardware-requirement (`requires:`) block. A Talent declares a CAPABILITY it
# needs (a substrate), never a raw customer tier as its contract; min_tier is the resolved
# cheapest tier that provides it, kept honest here. D204: max → dedicated VM.
_REQUIRES_SUBSTRATES = {"vm", "container"}
_REQUIRES_MIN_TIERS = {"lite", "power", "max"}
_SUBSTRATE_MIN_TIER = {"vm": "max"}   # the cheapest subscription tier that provides a substrate


def _requires_findings(bundle: Path) -> list[str]:
    """(15) A ``requires: {substrate, min_tier}`` block must be internally consistent: substrate
    ∈ {vm, container}, min_tier ∈ {lite, power, max}, and a ``substrate: vm`` need must name
    ``min_tier: max`` (the cheapest tier that provides a VM today, D204) — so the storefront gate
    + the runtime self-gate resolve to a plan that actually delivers the capability. Needs PyYAML
    (CI installs it); a bundle without the block is unaffected."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return []
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return []
    req = data.get("requires")
    if req is None:
        return []
    if not isinstance(req, dict):
        return ["agent-profile.yaml: `requires` must be a mapping, e.g. "
                "requires: {substrate: vm, min_tier: max}"]
    findings: list[str] = []
    substrate = req.get("substrate")
    min_tier = req.get("min_tier")
    if substrate is not None and substrate not in _REQUIRES_SUBSTRATES:
        findings.append(f"agent-profile.yaml: requires.substrate {substrate!r} is not one of "
                        f"{sorted(_REQUIRES_SUBSTRATES)}")
    if min_tier is not None and min_tier not in _REQUIRES_MIN_TIERS:
        findings.append(f"agent-profile.yaml: requires.min_tier {min_tier!r} is not one of "
                        f"{sorted(_REQUIRES_MIN_TIERS)}")
    need = _SUBSTRATE_MIN_TIER.get(substrate)
    if need and min_tier != need:
        findings.append(
            f"agent-profile.yaml: requires.substrate: {substrate} needs min_tier: {need} (the "
            f"cheapest tier that provides it, D204) but min_tier is {min_tier!r} — set "
            f"min_tier: {need} so the purchase-gate resolves to a plan that delivers the VM")
    if substrate is None and min_tier is not None:
        findings.append("agent-profile.yaml: requires.min_tier without requires.substrate — "
                        "declare the capability (the substrate) the tier stands for")
    return findings


# Check 16 — per-task model escalation (`task_escalations:`). v1 narrowing: the only
# automatic escalation target is `builder` (a `researcher` escalation is never automatic).
_TASK_ESCALATION_TIERS = {"builder"}


def _profile_skills(data: dict) -> set[str]:
    """The skills this bundle ships, per its `skills:` list (+ any `voice_skill:`)."""
    skills = {s for s in (data.get("skills") or []) if isinstance(s, str)}
    vs = data.get("voice_skill")
    if isinstance(vs, str) and vs:
        skills.add(vs)
    return skills


_ROLE_SLUG = re.compile(r"^[a-z][a-z0-9_]*$")


def _channel_role_findings(bundle: Path) -> list[str]:
    """(19) Shape-check the declared role lanes in ``routing.channels``.

    A Discuss bot serves two lanes: the CASUAL desk (``routing.channel_prompt`` + the
    top-level ``preload_skills``, used in every room an operator adds the bot to) and any
    number of DECLARED role lanes — a room the client bound to a named job. A role is a
    NAME, never a channel id: the client's own Odoo binds it to a room and the adapter pairs
    them at runtime, so a role that is misspelled here simply never matches and the lane
    silently degrades to the casual desk. That is the failure this check exists to prevent.

    Each entry needs a snake_case ``role``, unique in the profile, a non-empty
    ``channel_prompt`` (a lane with no persona of its own is just the casual desk), and
    ``preload_skills`` naming only skills THIS bundle ships. Needs PyYAML (CI installs it);
    a bundle with no ``channels:`` is unaffected."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return []
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return []
    routing = data.get("routing")
    if not isinstance(routing, dict):
        return []
    channels = routing.get("channels")
    if channels is None:
        return []
    if not isinstance(channels, list):
        return ["agent-profile.yaml: `routing.channels` must be a list of "
                "{role, channel_prompt, preload_skills} entries"]
    bundle_skills = _profile_skills(data)
    out: list[str] = []
    seen: set[str] = set()
    for i, entry in enumerate(channels):
        if not isinstance(entry, dict):
            out.append(f"routing.channels[{i}] must be a mapping")
            continue
        role = entry.get("role")
        label = role if isinstance(role, str) and role else f"[{i}]"
        if not isinstance(role, str) or not _ROLE_SLUG.match(role):
            out.append(
                f"routing.channels[{i}]: role {role!r} must be a snake_case name "
                "(the client binds this exact string to a channel — not an id, not a title)")
        elif role in seen:
            out.append(f"routing.channels: duplicate role '{role}'")
        else:
            seen.add(role)
        if not str(entry.get("channel_prompt") or "").strip():
            out.append(f"routing.channels '{label}': needs its own channel_prompt "
                       "(a declared lane with no persona is just the casual desk)")
        skills = entry.get("preload_skills") or []
        if not isinstance(skills, list):
            out.append(f"routing.channels '{label}': preload_skills must be a list")
            continue
        unknown = [s for s in skills if s not in bundle_skills]
        if unknown:
            out.append(f"routing.channels '{label}': preload_skills names "
                       f"{unknown} which this bundle does not ship")
    return out


def _task_escalation_findings(bundle: Path) -> list[str]:
    """(16) Shape-check an optional `task_escalations:` list in agent-profile.yaml.

    Each entry maps a fabrication-prone TASK to a stronger model applied only while the task
    runs: a `task` slug, `model_tier` ∈ {builder}, a required `model_tier_reason`, and a
    non-empty `skills` list naming skills THIS bundle ships. FLOOR-SMUGGLING (a set covering
    every skill in the bundle) FAILs — that is a bundle-wide floor by another name. Allowed on
    baked bundles (unlike the `model_tier` floor ban), so no delivery-mode gate here. Needs
    PyYAML (CI installs it); a bundle without the block is unaffected."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return []
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return []
    esc = data.get("task_escalations")
    if esc is None:
        return []
    if not isinstance(esc, list):
        return ["agent-profile.yaml: `task_escalations` must be a list of "
                "{task, model_tier, skills, model_tier_reason} entries"]
    bundle_skills = _profile_skills(data)
    out: list[str] = []
    seen_slugs: set[str] = set()
    covered: set[str] = set()
    for i, e in enumerate(esc):
        if not isinstance(e, dict):
            out.append(f"task_escalations[{i}] must be a mapping")
            continue
        task = e.get("task")
        label = task if isinstance(task, str) and task else f"[{i}]"
        if not isinstance(task, str) or not task:
            out.append(f"task_escalations[{i}]: missing a `task` slug")
        elif task in seen_slugs:
            out.append(f"task_escalations: duplicate task slug '{task}'")
        else:
            seen_slugs.add(task)
        tier = e.get("model_tier")
        if tier not in _TASK_ESCALATION_TIERS:
            out.append(f"task_escalations '{label}': model_tier {tier!r} must be one of "
                       f"{sorted(_TASK_ESCALATION_TIERS)} (v1: builder only — a researcher "
                       "escalation is never automatic)")
        if not str(e.get("model_tier_reason") or "").strip():
            out.append(f"task_escalations '{label}': a `model_tier_reason` is required "
                       "(why this task needs a stronger model)")
        skills = e.get("skills")
        if not isinstance(skills, list) or not skills:
            out.append(f"task_escalations '{label}': `skills` must be a non-empty list of "
                       "this bundle's skills that carry the task")
        else:
            for sk in skills:
                if sk not in bundle_skills:
                    out.append(f"task_escalations '{label}': skill '{sk}' is not one this "
                               f"bundle ships (declared: {sorted(bundle_skills)})")
                else:
                    covered.add(sk)
    if bundle_skills and covered >= bundle_skills:
        out.append("task_escalations cover EVERY skill in the bundle — that is a model floor "
                   "in disguise (it escalates the whole Talent, not a specific task). Use a "
                   "`model_tier` floor for a bundle-wide need, or narrow the escalation to the "
                   "fabrication-prone skills only")
    return out


# Check 17 — the selector-manifest ↔ human-doc twin gate. A browser Talent ships a
# machine-readable expected-selector manifest (a YAML with a `pages:` list of
# `fields:`/`submit:` selectors, restricted-talent-pattern §4e) AND a human-readable per-page
# selector map in a `.md`. The two are meant to stay in lockstep, but nothing asserts it —
# a selector edited in one twin and not the other is a silent dual-maintenance drift.
#
# A manifest MAY name its human twin with a top-level `doc_twin: <relative .md path>`.
# When it does, this gate asserts the two files declare the SAME set of concrete CSS
# field/submit selectors, and FAILs on any drift. Scope of the comparison (deliberate):
#   * `selector:` + `submit_selector:` values ONLY — NOT `fallbacks:`. The human doc
#     documents the PRIMARY anchor per field verbatim, but represents the machine
#     resilience ladders (`role=…`/`text=…` locators) and radio option VALUES with prose
#     / ellipsis, so a token-for-token fallback comparison is all false positives.
#   * value-normalized — a `[value=…]` ellipsis in the doc matches the yaml's concrete
#     `[value=Nee]` (radios are documented by field, not by option string).
#   * `role=`/`text=` Playwright locators and `<…>`/`…` placeholder tokens are excluded
#     (the doc carries these as labels/examples, never as a verbatim CSS twin).
# A manifest that ships no `doc_twin:` gets a soft WARN (see checklist_warnings) — the
# pair is unguarded, not wrong.
_SELECTOR_KEYS = ("selector", "submit_selector")
_PLACEHOLDER_MARKS = ("<", ">", "…", "...")


def _looks_like_selector_manifest(data: object) -> bool:
    """A parsed YAML is an expected-selector manifest when it has a ``pages:`` list whose
    items carry ``fields:`` or ``submit:`` — the §4e schema. Filename-agnostic (a manifest
    can be named anything; the client owns the name)."""
    if not isinstance(data, dict):
        return False
    pages = data.get("pages")
    if not isinstance(pages, list):
        return False
    return any(isinstance(p, dict) and ("fields" in p or "submit" in p) for p in pages)


def _comparable_selector(tok: str) -> str | None:
    """Normalize one selector token for twin comparison, or None if it is not a concrete
    CSS field/submit selector we can compare across the two files (a role=/text= locator
    or a `<…>`/`…` placeholder)."""
    t = re.sub(r"\s+", " ", tok.strip().strip('"').strip("'"))
    if not t or t.startswith(("role=", "text=")):
        return None
    shaped = t.startswith(("#", ".", "[")) or "[name=" in t or "[value=" in t
    if not shaped:
        return None
    # Radios are documented by field, not by option string: the human doc writes a
    # `[value=…]` ellipsis (or spells the full option) where the yaml has the concrete
    # value. Strip the option value FIRST, then reject a `<placeholder>` anchor — so a
    # radio's `[value=…]` ellipsis normalizes to a real field anchor while a teaching
    # `#<veldnaam>` example is still excluded.
    t = re.sub(r"\[value=[^\]]*\]", "", t)
    if not t or any(m in t for m in _PLACEHOLDER_MARKS):
        return None
    return t


def _manifest_selectors(data: object) -> set[str]:
    out: set[str] = set()

    def walk(o: object) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "fallbacks":
                    continue
                if k in _SELECTOR_KEYS and isinstance(v, str):
                    c = _comparable_selector(v)
                    if c:
                        out.add(c)
                else:
                    walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(data)
    return out


def _doc_selectors(md_text: str) -> set[str]:
    """Every backtick-quoted, concrete CSS selector token in the human doc (newlines inside
    a wrapped token collapsed so a token split across two lines still resolves)."""
    blob = md_text.replace("\n", " ")
    out: set[str] = set()
    for m in re.findall(r"`([^`]+)`", blob):
        c = _comparable_selector(m)
        if c:
            out.add(c)
    return out


def _iter_selector_manifests(bundle: Path):
    """Yield (path, parsed-data) for every selector manifest in the bundle."""
    if yaml is None:
        return
    for mf in sorted(bundle.rglob("*.y*ml")):
        if _SKIP_DIRS & set(mf.parts):
            continue
        try:
            data = yaml.safe_load(mf.read_text())
        except (yaml.YAMLError, OSError):
            continue
        if _looks_like_selector_manifest(data):
            yield mf, data


def _selector_twin_findings(bundle: Path) -> list[str]:
    """(17) Assert manifest ↔ ``doc_twin`` selector-set equality; FAIL on drift. A manifest
    with no ``doc_twin`` is handled softly in checklist_warnings, not here. Needs PyYAML
    (CI installs it); a bundle with no selector manifest is unaffected."""
    out: list[str] = []
    for mf, data in _iter_selector_manifests(bundle):
        twin = data.get("doc_twin")
        if not twin or not isinstance(twin, str):
            continue
        rel = mf.relative_to(bundle)
        doc = mf.parent / twin
        if not doc.is_file():
            out.append(f"{rel}: doc_twin points at {twin!r}, which is not a file next to "
                       "the manifest")
            continue
        y = _manifest_selectors(data)
        m = _doc_selectors(doc.read_text(errors="ignore"))
        yaml_only = sorted(y - m)
        doc_only = sorted(m - y)
        if not (yaml_only or doc_only):
            continue
        parts: list[str] = []
        if yaml_only:
            parts.append(f"in the manifest but not in {twin}: {', '.join(yaml_only)}")
        if doc_only:
            parts.append(f"in {twin} but not in the manifest: {', '.join(doc_only)}")
        out.append(
            f"{rel}: selector twin DRIFT vs {twin} — " + "; ".join(parts) +
            " (a field/submit selector was changed in one twin but not the other; "
            "reconcile both, or if it is a doc example wrap it as a `<placeholder>`)"
        )
    return out


def _selector_twin_warnings(bundle: Path) -> list[str]:
    """(17, soft) A bundle that ships a selector manifest with no ``doc_twin:`` has an
    unguarded human/machine pair — the twin can silently drift. Not a FAIL (the twin may
    not exist yet); a nudge to declare it."""
    out: list[str] = []
    for mf, data in _iter_selector_manifests(bundle):
        if not (isinstance(data, dict) and data.get("doc_twin")):
            out.append(
                f"{mf.relative_to(bundle)} is a selector manifest with no `doc_twin:` — "
                "its human-doc twin is unguarded; declare `doc_twin: <map>.md` so check 17 "
                "keeps the pair honest"
            )
    return out


def _summary_check_warnings(bundle: Path) -> list[str]:
    """(Snapshot check, soft) A bot that fills a third-party form — it ships a selector
    manifest — must file from a record snapshot a compaction cannot take, and must compare
    the portal's review page with that snapshot before any save.

    On a real government filing in September 2026 three runs compacted, lost the record
    they were filling from, and saved drafts with a guessed country, an invented date and
    an invented person; the review page showed none of it, because the worker row was
    collapsed. So: declare ``record_pin:`` in ``agent-profile.yaml`` (the platform pins the
    record in the system prompt), and a ``summary_check:`` block with ``sections:`` in the
    manifest (each label the review page prints, and the snapshot key it must equal).
    Soft, because a bot with no irreversible save does not need it.
    """
    out: list[str] = []
    profile = _profile_data(bundle)
    pin = profile.get("record_pin") if isinstance(profile, dict) else None
    has_pin = isinstance(pin, dict) and bool(pin.get("fields"))
    for mf, data in _iter_selector_manifests(bundle):
        rel = mf.relative_to(bundle)
        if not has_pin:
            out.append(
                f"{rel}: this bot fills a form, but agent-profile.yaml declares no "
                "`record_pin:` — pin the record it files, so a context compaction cannot "
                "take it (restricted-talent-pattern §6)"
            )
        check = data.get("summary_check") if isinstance(data, dict) else None
        sections = check.get("sections") if isinstance(check, dict) else None
        if not (isinstance(sections, list) and sections):
            out.append(
                f"{rel}: no `summary_check:` with `sections:` — declare the fields the bot "
                "compares with its record snapshot on the review page before any save, "
                "every collapsed row expanded (restricted-talent-pattern §4e)"
            )
    return out


def _neutralize_findings(bundle: Path) -> list[str]:
    """(13) An outbound-action Talent MUST ship a well-shaped neutralize.yaml that covers
    every declared required cron. A self-contained Talent with no outbound action needs
    none; a neutralize.yaml that IS present is shape-checked regardless."""
    neu = bundle / "neutralize.yaml"
    required = required_cron_jobs(bundle)
    needs = bool(required) or _has_external_seam(bundle)
    if not neu.is_file():
        if needs:
            prof = bundle / "agent-profile.yaml"
            why = "required cron jobs"
            if not required:
                try:
                    pdata = yaml.safe_load(prof.read_text()) or {} if yaml and prof.is_file() else {}
                except yaml.YAMLError:
                    pdata = {}
                if pdata.get("connections"):
                    why = "named connections (odoo or portal)"
                elif pdata.get("seam"):
                    why = "a legacy seam declaration"
                else:
                    why = "an outbound bind"
            return [f"declares an outbound action ({why}) but ships no neutralize.yaml — a "
                    "clone of this Talent's real state would inherit it and fire a live "
                    "action; ship neutralize.yaml (kind: crons disables every declared job, "
                    "kind: sql/checklist repoints connections) — P4 fail-closed gate"]
        return []
    if yaml is None:
        return []          # the structural check needs PyYAML; CI installs it
    try:
        data = yaml.safe_load(neu.read_text()) or {}
    except yaml.YAMLError as e:
        return [f"neutralize.yaml does not parse: {e}"]
    steps = data.get("steps")
    if not isinstance(steps, list):
        return ["neutralize.yaml has no `steps:` list"]
    out: list[str] = []
    seen: set[str] = set()
    disabled: set[str] = set()
    has_sql = False
    for i, s in enumerate(steps):
        if not isinstance(s, dict) or not s.get("id"):
            out.append(f"neutralize.yaml steps[{i}] has no `id`")
            continue
        sid = s["id"]
        if sid in seen:
            out.append(f"neutralize.yaml duplicate step id '{sid}'")
        seen.add(sid)
        kind = s.get("kind")
        if kind not in ("sql", "crons", "checklist"):
            out.append(f"neutralize step '{sid}': kind must be sql|crons|checklist (got {kind!r})")
        elif kind == "sql":
            has_sql = True
            if not str(s.get("sql") or "").strip():
                out.append(f"neutralize step '{sid}': kind sql but no `sql` body")
        elif kind == "crons":
            names = ((s.get("crons") or {}).get("disable")) or []
            if not names:
                out.append(f"neutralize step '{sid}': kind crons but lists no jobs to disable")
            disabled |= {n for n in names if n}
        elif kind == "checklist" and not s.get("ref"):
            out.append(f"neutralize step '{sid}': kind checklist but no `ref` to references/neutralize.md")
    if has_sql and not (data.get("db") or any(
            isinstance(s, dict) and s.get("db") for s in steps)):
        out.append("neutralize.yaml has sql steps but no `db:` (top-level or per-step)")
    uncovered = [j for j in required if j not in disabled]
    if uncovered:
        out.append(f"neutralize.yaml does not disable every required cron: {uncovered} "
                   "still live — a clone would fire them (add them to a `crons` step's disable list)")
    return out


def _cron_policy_entries(bundle: Path) -> list[dict]:
    """The per-job cron cost policy declared in agent-profile.yaml's ``crons:`` list
    ([] if none / PyYAML absent). Each entry: ``name`` + ``frequency`` + ``model`` +
    ``max_turns`` (+ optional ``model_justification`` / ``expected_cost``)."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return []
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return []
    crons = data.get("crons")
    return [c for c in crons if isinstance(c, dict)] if isinstance(crons, list) else []


def _cron_policy_findings(bundle: Path) -> list[str]:
    """(14) Scheduled-cron cost policy. Every REQUIRED cron (the always-on ``jobs:``
    schedule, same scope as the neutralize gate — gated opt-in jobs are out of scope)
    must carry a cost policy in agent-profile.yaml ``crons:``: a ``model:`` and a positive
    ``max_turns:`` (an unbounded cron turn can loop and drain credits). A daily-or-more job
    pinned ABOVE the cheap ``lite`` tier must ship a written ``model_justification:`` (a
    costly persona on a recurring schedule is the cron cost footgun — default to ``lite``,
    justify anything above it). Also cross-checks that the ``crons:`` policy names match the
    required job names (a typo'd policy never binds to a real job)."""
    if yaml is None:
        return []          # needs PyYAML to read the policy; CI installs it, so it runs there
    required = required_cron_jobs(bundle)
    policy = {c["name"]: c for c in _cron_policy_entries(bundle) if c.get("name")}
    out: list[str] = []
    for name in required:
        c = policy.get(name)
        if c is None:
            out.append(f"cron '{name}': no cost policy in agent-profile.yaml `crons:` — every "
                       "scheduled cron must declare `model:` + a positive `max_turns:` (an "
                       "unbounded cron can loop and drain credits)")
            continue
        mt = c.get("max_turns")
        if not isinstance(mt, int) or mt <= 0:
            out.append(f"cron '{name}': no positive `max_turns:` — bound the turn (an "
                       "unbounded cron can loop and drain credits)")
        freq = str(c.get("frequency") or "").strip().lower()
        model = str(c.get("model") or "assistant").strip().lower()
        if (freq in _DAILY_OR_MORE
                and _PERSONA_RANK.get(model, 1) > _PERSONA_RANK["lite"]
                and not str(c.get("model_justification") or "").strip()):
            out.append(f"cron '{name}': {freq} job pinned to '{model}' (above `lite`) with no "
                       "`model_justification:` — a costly persona on a daily+ schedule is a "
                       "recurring cost; pin `lite` or justify it in writing")
    for name in policy:
        if name not in required:
            out.append(f"agent-profile.yaml `crons:` names '{name}' with no matching required "
                       "cron in required_artifacts.yaml (name drift — the policy never binds)")
    return out


def _semver_tuple(v: str | None):
    if not v or not _SEMVER.match(v):
        return None
    core = v.split("+")[0].split("-")[0]
    return tuple(int(x) for x in core.split("."))


def _local_module_names(bundle: Path) -> set[str]:
    """Top-level module names resolvable as ``*.py`` / packages inside the bundle."""
    names: set[str] = set()
    for p in bundle.rglob("*.py"):
        if "tests" in p.parts or "__pycache__" in p.parts:
            continue
        names.add(p.stem)
        # package dirs: skills/foo/bar/__init__.py → bar (and parent package names)
        if p.name == "__init__.py":
            names.add(p.parent.name)
    return names


def _catalog_sibling_module_names(bundle: Path) -> set[str]:
    """Top-level module names resolvable as ``scripts/*.py`` in a SIBLING bundle under the
    same catalog root (``skills/<other>/scripts/``).

    A consumer Talent may deliberately import a shared wire another Talent publishes — e.g.
    ``odoo-community``'s ``local_odoo_rpc.py`` / ``local_odoo_paths.py``, which CrmBot and
    WebsiteBot both import after inserting that sibling's ``scripts/`` dir onto ``sys.path``
    (env var → catalog-sibling walk → box path). That module ships inside this open catalog,
    reviewed the same as the consumer's own code — it is not an unvetted pip dependency, so
    it must not trip the UV RUNTIME LOCK check (18) below. Scoped to ``scripts/`` (not a
    bundle's ``tests/``) because that is the only tree the platform delivers to a box."""
    names: set[str] = set()
    catalog = bundle.parent
    if not catalog.is_dir():
        return names
    for sibling in catalog.iterdir():
        if sibling == bundle or not sibling.is_dir():
            continue
        scripts_dir = sibling / "scripts"
        if not scripts_dir.is_dir():
            continue
        names.update(p.stem for p in scripts_dir.glob("*.py"))
    return names


def _third_party_imports_in_bundle(bundle: Path) -> dict[str, set[str]]:
    """Map relpath → non-stdlib / non-local / non-platform import tops.

    Requires Python ≥3.10 (``sys.stdlib_module_names``). On older interpreters returns
    ``{}`` so the check is skipped rather than false-positiving every import."""
    if not hasattr(sys, "stdlib_module_names"):
        return {}
    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    local = _local_module_names(bundle) | _catalog_sibling_module_names(bundle)
    out: dict[str, set[str]] = {}
    for p in sorted(bundle.rglob("*.py")):
        if "tests" in p.parts or "__pycache__" in p.parts:
            continue
        try:
            tree = ast.parse(p.read_text(errors="ignore"), filename=str(p))
        except SyntaxError:
            continue
        tops: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    tops.add(a.name.split(".", 1)[0])
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                tops.add(n.module.split(".", 1)[0])
        third = {
            t for t in tops
            if t not in stdlib and t not in local and t not in _PLATFORM_PYTHON_MODULES
        }
        if third:
            out[str(p.relative_to(bundle))] = third
    return out


def _uv_runtime_findings(bundle: Path) -> list[str]:
    """(18) A Talent script that imports a third-party lib must ship ``pyproject.toml`` +
    ``uv.lock`` (hash-pinned); when ``uv`` is on PATH, ``uv lock --check`` must pass."""
    out: list[str] = []
    third = _third_party_imports_in_bundle(bundle)
    has_pyproject = (bundle / "pyproject.toml").is_file()
    has_lock = (bundle / "uv.lock").is_file()
    if third and not (has_pyproject and has_lock):
        samples = ", ".join(
            f"{rel} imports {sorted(mods)}"
            for rel, mods in list(third.items())[:3]
        )
        out.append(
            "tenant scripts import third-party modules but the Talent has no "
            f"`pyproject.toml` + `uv.lock` ({samples}). Ship a locked uv project; the "
            "platform syncs it into ~/.hermes/runtimes/<slug>/ at converge — invoke via "
            "`talent-run <slug> <rel-script>` (not bare python3)"
        )
    if has_pyproject and not has_lock:
        out.append("ships `pyproject.toml` but no `uv.lock` — run `uv lock` and commit both")
    if has_lock and not has_pyproject:
        out.append("ships `uv.lock` but no `pyproject.toml` — both are required together")
    if has_pyproject and has_lock and shutil.which("uv"):
        try:
            r = subprocess.run(
                ["uv", "lock", "--check"], cwd=bundle,
                capture_output=True, text=True, timeout=60, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            out.append(f"`uv lock --check` could not run: {exc}")
        else:
            if r.returncode != 0:
                err = (r.stderr or r.stdout or "").strip().splitlines()
                detail = err[-1] if err else f"exit {r.returncode}"
                out.append(
                    f"`uv lock --check` failed — lock is stale vs pyproject.toml ({detail}). "
                    "Re-run `uv lock` and commit the updated lock"
                )
    return out


def check_upgrade_coherence(prev: dict, cur: dict) -> list[str]:
    """Cross-VERSION coherence between a prior published bundle state and the current one.

    ``prev`` / ``cur`` are ``{"version": "<semver>", "migration_ids": [<id>, ...]}``. Catches
    a renumbered/renamed/removed shipped migration id (ids are append-only) and a new
    migration shipped WITHOUT a MINOR/MAJOR bump (the forgotten-bump footgun). Pure — wired
    into CI / at delivery, where the prior state is read from the merge base or the live
    delivered commit. Returns [] when coherent."""
    out: list[str] = []
    cv = _semver_tuple(cur.get("version"))
    if cv is None:
        return [f"current version '{cur.get('version')}' is not valid semver"]
    pv = _semver_tuple(prev.get("version"))
    if pv is None:
        return out  # first publish (or no prior) — nothing to compare against
    pids = list(prev.get("migration_ids") or [])
    cids = list(cur.get("migration_ids") or [])
    append_only = cids[:len(pids)] == pids
    if not append_only:
        out.append("migrations are not append-only: a shipped id was renamed, renumbered, "
                   f"or removed (was {pids}, now {cids}) — never mutate a shipped id")
    new_ids = cids[len(pids):] if append_only else [i for i in cids if i not in pids]
    if new_ids:
        if cv <= pv:
            out.append(f"new migration(s) {new_ids} added without a version bump "
                       f"({prev.get('version')} -> {cur.get('version')}): bump MINOR or MAJOR")
        elif (cv[0], cv[1]) == (pv[0], pv[1]):
            out.append(f"new migration(s) {new_ids} need a MINOR or MAJOR bump, not just "
                       f"PATCH ({prev.get('version')} -> {cur.get('version')})")
    return out


def _is_comment_line(line: str) -> bool:
    """A line that documents rather than executes — a comment or a blockquote.

    Command-hygiene (tripwires + CREATE TABLE) is additionally gated to ``` fenced
    code blocks, so a runnable command belongs in a fence; put recipes there, not in a
    table cell or inline prose, and the lint reasons about them correctly.
    """
    s = line.lstrip()
    return s.startswith("#") or s.startswith(">")


# --------------------------------------------------------------------------- #
# Check 20 — the declared `connections:` map, and the readiness gate it arms.   #
# --------------------------------------------------------------------------- #
#
# A `connections:` entry the platform cannot parse is SKIPPED IN SILENCE, and that
# is the failure this check exists for. The tenant then meets a Talent whose seam
# simply is not there: no error at delivery, no error at load, and a bot that
# answers as if it had a data plane. So every rule the registry enforces at write
# time is mirrored here, where a violation is an author's red PR rather than a
# customer's broken bot.
#
# The rules below are the registry's own, copied deliberately rather than
# imported: this file has to run in a foreign repo's CI with no Oteny checkout.
# The pair that must not drift is `_check_env_bindings` on the platform side and
# `_ENV_BINDING_*` here. Each mirrored constant names its source.
_CONNECTION_KINDS = {"odoo", "odoo_json2", "portal", "saas"}

# Mirrors the platform's `_ENV_VAR_RE` (hh/models/credential.py).
_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
# Mirrors `_MANAGED_ENV_PREFIXES` + `_MANAGED_ENV_KEYS`: names the platform owns, so a
# grant may never take one. The one carve-out is the `OTENY_CONN_` namespace, which a
# connection legitimately binds.
_MANAGED_ENV_PREFIXES = ("OTENY_", "TELEGRAM_")
_MANAGED_ENV_KEYS = {
    "BROWSER_INACTIVITY_TIMEOUT", "TZ", "HERMES_EPHEMERAL_SYSTEM_PROMPT",
    "GATEWAY_ALLOW_ALL_USERS", "DISCUSS_ALLOW_ALL_USERS", "DISCUSS_HOME_CHANNEL",
    "API_SERVER_KEY", "API_SERVER_HOST", "API_SERVER_PORT",
}
_CONNECTIONS_ENV_PREFIX = "OTENY_CONN_"
# Mirrors `_is_payload_field`: lower snake case, starts with a letter, at most 64 chars.
_PAYLOAD_FIELD_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
# Mirrors `_NEVER_BOUND_FIELDS`. A box receives the access token and nothing else; the
# refresh token and the two exchange inputs never leave the control plane.
_NEVER_BOUND_FIELDS = {"refresh_token", "pkce_verifier", "authorization_code"}
# A provider row's `code` — a slug an operator types, so the shape is asserted and the
# EXISTENCE is not. Only the live registry knows which providers are configured, and a
# lint that guessed from a baked-in list would refuse a provider added last week.
_PROVIDER_CODE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")

# An environment variable a bundle script reads that LOOKS like a credential. §7.1 says
# a script that reads one must declare the connection that supplies it, so an undeclared
# read is a Talent that will fail at run time with nothing to point the owner at.
# A bare ``_KEY`` is deliberately NOT here. This check FAILS a build, and ``SORT_KEY`` /
# ``CACHE_KEY`` / ``PRIMARY_KEY`` are ordinary non-credential names — a false FAIL is worse
# than a missed declaration, which the registry catches later anyway.
_CREDENTIAL_ENV_SUFFIXES = (
    "_TOKEN", "_API_KEY", "_APIKEY", "_SECRET", "_PASSWORD", "_PAT", "_CREDENTIAL",
)
_ENV_READ_RE = re.compile(
    r"""os\.(?:environ\.get|getenv)\(\s*["']([A-Z][A-Z0-9_]*)["']"""
    r"""|os\.environ\[\s*["']([A-Z][A-Z0-9_]*)["']\s*\]"""
)


def _is_managed_env_var(name: str) -> bool:
    n = (name or "").strip().upper()
    return n in _MANAGED_ENV_KEYS or n.startswith(_MANAGED_ENV_PREFIXES)


def _profile_data(bundle: Path) -> dict:
    """agent-profile.yaml as a dict ({} if absent / unparseable / no PyYAML)."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return {}
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _declared_connections(bundle: Path) -> dict:
    """The raw `connections:` mapping from agent-profile.yaml ({} if none / no PyYAML)."""
    conns = _profile_data(bundle).get("connections")
    return conns if isinstance(conns, dict) else {}


def _connection_artifacts(bundle: Path) -> list[dict]:
    """The `kind: connection` artifacts declared in required_artifacts.yaml."""
    man = bundle / "required_artifacts.yaml"
    if yaml is None or not man.is_file():
        return []
    try:
        data = yaml.safe_load(man.read_text()) or {}
    except yaml.YAMLError:
        return []
    return [
        a for a in (data.get("artifacts") or [])
        if isinstance(a, dict) and a.get("kind") == "connection"
    ]


def _talent_run_findings(bundle: Path) -> list[str]:
    """(21) ``talent_run`` helpers. A Talent that lists the ``talent_run`` toolset ships the
    helpers the model may start under ``talent_run.helpers`` — each a path relative to the
    Talent root, with no ``..`` segment, naming a file in the bundle. An empty list, a
    ``talent_run:`` block without the toolset name, or the reverse, is a finding, because
    the enum is the lock (D389) and a helper the box cannot find is a tool that never
    mounts. Needs PyYAML (CI installs it)."""
    prof = bundle / "agent-profile.yaml"
    if yaml is None or not prof.is_file():
        return []
    try:
        data = yaml.safe_load(prof.read_text()) or {}
    except yaml.YAMLError:
        return []
    if not isinstance(data, dict):
        return []
    contrib = [str(t or "").strip() for t in (data.get("toolset_contribution") or [])]
    listed = "talent_run" in contrib
    block = data.get("talent_run")
    out: list[str] = []
    if block is None and not listed:
        return out
    if block is not None and not listed:
        out.append("agent-profile.yaml: carries a `talent_run:` block but does not list "
                   "`talent_run` under `toolset_contribution` — the helpers never mount")
    helpers = block.get("helpers") if isinstance(block, dict) else None
    if listed and not helpers:
        out.append("agent-profile.yaml: lists `talent_run` with no `talent_run.helpers` — "
                   "name the scripts the model may start (the enum is the lock)")
        return out
    for rel in helpers or []:
        if not isinstance(rel, str) or not rel.strip():
            out.append(f"agent-profile.yaml: talent_run.helpers entry {rel!r} is not a path")
            continue
        raw = rel.strip()
        parts = [x for x in raw.replace("\\", "/").split("/") if x not in ("", ".")]
        if raw.startswith(("/", "\\")):
            out.append(f"agent-profile.yaml: talent_run.helpers {raw!r} is absolute — "
                       "a helper path is relative to the Talent root")
            continue
        if ".." in parts or not parts:
            out.append(f"agent-profile.yaml: talent_run.helpers {raw!r} escapes the Talent "
                       "(a `..` segment) — a helper lives inside the bundle")
            continue
        if not (bundle / "/".join(parts)).is_file():
            out.append(f"agent-profile.yaml: talent_run.helpers {raw!r} is not a file in the "
                       "bundle — ship it, or drop it from the list")
    return out


def _saas_env_findings(name: str, env: dict) -> list[str]:
    """Every binding rule the registry would refuse at write time, checked here first."""
    out: list[str] = []
    for var, field in env.items():
        var, field = str(var or "").strip(), str(field or "").strip()
        if not _ENV_VAR_RE.match(var):
            out.append(f"connection '{name}': env var {var!r} is invalid — UPPER_SNAKE_CASE "
                       "letters, digits and underscores, 3-64 chars, starting with a letter")
            continue
        if _is_managed_env_var(var) and not var.startswith(_CONNECTIONS_ENV_PREFIX):
            out.append(f"connection '{name}': env var {var!r} is reserved for managed "
                       "configuration — the registry refuses it; use a provider-specific "
                       "name like BASECAMP_TOKEN")
        if field in _NEVER_BOUND_FIELDS:
            out.append(f"connection '{name}': binds {var} to {field!r}, which never leaves "
                       "the control plane — a box receives the access token and nothing else")
        elif not _PAYLOAD_FIELD_RE.match(field):
            out.append(f"connection '{name}': binds {var} to payload field {field!r} — use "
                       "lower snake case, e.g. access_token")
    return out


def _credential_env_reads(bundle: Path) -> dict[str, set[str]]:
    """Map credential-shaped env var → the bundle files that read it. Tests excluded."""
    out: dict[str, set[str]] = {}
    for p in sorted(bundle.rglob("*.py")):
        if _SKIP_DIRS & set(p.parts) or "tests" in p.parts:
            continue
        text = p.read_text(errors="ignore")
        for m in _ENV_READ_RE.finditer(text):
            var = m.group(1) or m.group(2) or ""
            if not var.endswith(_CREDENTIAL_ENV_SUFFIXES) or _is_managed_env_var(var):
                continue
            out.setdefault(var, set()).add(str(p.relative_to(bundle)))
    return out


def _connection_findings(bundle: Path) -> list[str]:
    """(20) The `connections:` declaration, and the readiness gate a required one arms."""
    if yaml is None:
        return []          # needs PyYAML to read the profile; CI installs it
    raw = _declared_connections(bundle)
    out: list[str] = []
    claimed: dict[str, str] = {}     # ENV_VAR -> the connection that claimed it
    declared_env: set[str] = set()
    required_saas: set[str] = set()
    saas_env: dict[str, set[str]] = {}
    for name, spec in raw.items():
        name = str(name or "").strip()
        if not name:
            out.append("connections: an entry has an empty name — the name is how a Talent, "
                       "a tool call and the owner's console all address the grant")
            continue
        if not isinstance(spec, dict):
            out.append(f"connection '{name}': the entry is not a mapping, so the platform "
                       "skips it silently and the Talent ships with no seam")
            continue
        kind = str(spec.get("kind") or "").strip().lower()
        if kind not in _CONNECTION_KINDS:
            out.append(f"connection '{name}': kind {kind or '(unset)'!r} is not one of "
                       f"{sorted(_CONNECTION_KINDS)} — the platform SKIPS an unknown kind "
                       "in silence, so the Talent would ship with no seam and no error")
            continue
        if kind != "saas":
            continue
        provider = str(spec.get("provider") or "").strip()
        if not provider:
            out.append(f"connection '{name}': kind saas declares no `provider:` — the "
                       "provider code says which registered OAuth client the grant is for")
        elif not _PROVIDER_CODE_RE.match(provider):
            out.append(f"connection '{name}': provider {provider!r} is not a provider code — "
                       "use the registry's lower-case slug, e.g. basecamp")
        env = spec.get("env")
        if not isinstance(env, dict) or not env:
            out.append(f"connection '{name}': kind saas declares no `env:` map — without one "
                       "the grant binds nothing and no script can read the credential")
            env = {}
        out += _saas_env_findings(name, env)
        for var in env:
            var = str(var or "").strip()
            declared_env.add(var)
            saas_env.setdefault(name, set()).add(var)
            if var in claimed and claimed[var] != name:
                out.append(f"connections '{claimed[var]}' and '{name}' both bind {var} — the "
                           "registry holds one (tenant, ENV_VAR) slot, so the second grant is "
                           "refused; give one of them its own variable")
            claimed[var] = name
        scopes = spec.get("scopes")
        if scopes is not None and not (
            isinstance(scopes, list) and all(isinstance(sc, str) for sc in scopes)
        ):
            out.append(f"connection '{name}': `scopes:` must be a list of strings")
        required = spec.get("required")
        if required is not None and not isinstance(required, bool):
            out.append(f"connection '{name}': `required:` must be true or false "
                       f"(got {required!r})")
        if required is True:
            required_saas.add(name)
            if str(_profile_data(bundle).get("delivery") or "").strip() == "baked":
                out.append(
                    f"connection '{name}': `required: true` on a `delivery: baked` "
                    "bundle — a baked bundle ships to EVERY box, so this would put the "
                    "whole fleet NOT-READY on an account nobody asked for. Ship the "
                    "Talent as `delivery: purchased`, or drop `required:`")

    # A required connection that arms no readiness gate is the silent half-work the gate
    # exists to stop: the Talent loads, selfcheck says READY, and the first tool call fails
    # with nothing to point the owner at.
    artifacts = {str(a.get("name") or "").strip(): a for a in _connection_artifacts(bundle)}
    for name in sorted(required_saas):
        art = artifacts.get(name)
        if art is None:
            out.append(f"connection '{name}': declared `required: true` but "
                       "required_artifacts.yaml has no `kind: connection` artifact for it — "
                       "the readiness gate never fires, so the Talent reports READY with no "
                       "credential")
            continue
        covered = {str(v).strip() for v in (art.get("env_vars") or []) if str(v or "").strip()}
        short = sorted(saas_env.get(name, set()) - covered)
        if short:
            out.append(f"connection '{name}': the readiness artifact does not list "
                       f"{short} under `env_vars:` — an unlisted variable is never checked")
    for name in sorted(artifacts):
        if name not in saas_env:
            out.append(f"required_artifacts.yaml declares a `kind: connection` artifact for "
                       f"'{name}' with no matching `kind: saas` entry under `connections:` "
                       "(name drift — the gate judges a connection nothing declares)")

    # §7.1: a script that reads a credential env var must declare the connection.
    for var, files in sorted(_credential_env_reads(bundle).items()):
        if var not in declared_env:
            out.append(f"{sorted(files)[0]} reads {var} but no `connections:` entry binds it — "
                       "declare the connection that supplies it (kind: saas), so the platform "
                       "can gate readiness on the grant instead of the tenant meeting an "
                       "unset variable")
    return out


def _turn_budget_findings(bundle: Path) -> list[str]:
    """``agent_max_turns`` is honoured only on the Talent that declares itself the box's
    one job: a Discuss business bot (``routing.channel: discuss``) or an explicitly
    tool-restricted Talent (``restrictions.tool_use: true``). The platform's render gate
    (hermeshost ``deploy/skills.py`` ``_can_declare_agent_max_turns``) ignores it on any
    other bundle, because such a bundle is a passenger and must never move the fleet's
    turn budget (``crm-bot``'s 24 once capped every personal bot). A declaration the
    platform ignores is silent dead config, so it is a finding here.

    The ``delivery:`` label plays no part. It says whether the Talent comes with the bot
    or is sold à la carte; it does not decide which boxes carry the bundle. A ``baked``
    external Talent such as Barney reaches only the tenants bound to it, and its
    200-turn filing budget is exactly what the key is for."""
    data = _profile_data(bundle)
    if not data or data.get("agent_max_turns") is None:
        return []
    routing = data.get("routing")
    discuss = isinstance(routing, dict) and routing.get("channel") == "discuss"
    restr = data.get("restrictions")
    restricted = isinstance(restr, dict) and bool(restr.get("tool_use"))
    if discuss or restricted:
        return []
    return [
        "agent-profile.yaml: `agent_max_turns` on a Talent that is neither Discuss-routed "
        "(`routing.channel: discuss`) nor tool-restricted (`restrictions.tool_use: true`) "
        "— the platform ignores it there, so the bot keeps the fleet's turn budget; drop "
        "`agent_max_turns`, or scope the Talent to its one job"
    ]


def _chat_secret_solicit_findings(bundle: Path) -> list[str]:
    """Talent markdown must not tell the bot to collect a secret in chat."""
    out: list[str] = []
    for p in sorted(bundle.rglob("*.md")):
        if _SKIP_DIRS & set(p.parts) or "tests" in p.parts:
            continue
        rel = p.relative_to(bundle)
        try:
            text = p.read_text(errors="ignore")
        except OSError:
            continue
        for ln, line in enumerate(text.splitlines(), 1):
            if _LINT_OK in line:
                continue
            if not _CHAT_SECRET_SOLICIT.search(line):
                continue
            if _NEGATIVE.search(line):
                continue
            out.append(
                f"{rel}:{ln}: asks the owner to send a secret in chat — "
                "offer the secure intake link in the same turn "
                "(connect_account / connect_login)"
            )
    return out


def lint_bundle(bundle: Path) -> list[str]:
    """Return a list of build-time violations for one bundle dir ('' = clean)."""
    findings: list[str] = []
    is_talent = (bundle / "required_artifacts.yaml").is_file()

    # (1) shipped tenant-state / data-plane artifacts.
    for pat in _STATE_GLOBS:
        for p in bundle.rglob(pat):
            if _SKIP_DIRS & set(p.parts):
                continue
            findings.append(
                f"ships tenant-state artifact {p.relative_to(bundle)} "
                "(belongs in the data plane ~/.hermes/data/<bot>/, never delivered)"
            )

    # (9) a Talent declares its persona/routing profile.
    if is_talent and not (bundle / "agent-profile.yaml").is_file():
        findings.append(
            "declares required_artifacts.yaml (a Talent) but has no agent-profile.yaml "
            "(a publishable Talent needs its persona/routing profile)"
        )

    # (11)+(12) versioning + migration shape — Talent only. The version check needs the
    # profile to exist (the (9) finding already covers its absence), so guard on it.
    if is_talent and (bundle / "agent-profile.yaml").is_file():
        findings += _version_findings(bundle)
    if is_talent:
        findings += _migration_shape_findings(bundle)
        findings += _neutralize_findings(bundle)   # (13) outbound-action Talent must de-fang clones
        findings += _cron_policy_findings(bundle)  # (14) scheduled-cron cost policy
        findings += _requires_findings(bundle)     # (15) requires: substrate↔min_tier consistency
        findings += _task_escalation_findings(bundle)  # (16) per-task model escalation shape
        findings += _channel_role_findings(bundle)     # (19) declared Discuss role lanes
        findings += _uv_runtime_findings(bundle)       # (18) third-party imports ⇒ uv.lock
        findings += _chat_secret_solicit_findings(bundle)
        findings += _talent_run_findings(bundle)       # (21) talent_run helpers ship and stay inside

    # (20) connections: + the readiness gate — EVERY bundle, not only a Talent. An infra
    # default skill that declares `connections:` sets the map for the whole bot (the
    # first-declaring-bundle rule), so a silent skip there is the most expensive one.
    findings += _connection_findings(bundle)
    findings += _turn_budget_findings(bundle)

    # (17) selector-manifest ↔ human-doc twin equality — self-gates on a manifest with a
    # declared doc_twin, so it runs on any bundle (a shared browser bundle may ship one).
    findings += _selector_twin_findings(bundle)

    for p in sorted(bundle.rglob("*")):
        if not p.is_file() or p.suffix not in _TEXT_SUFFIXES or _SKIP_DIRS & set(p.parts):
            continue
        rel = p.relative_to(bundle)
        text = p.read_text(errors="ignore")
        is_md = p.suffix == ".md"
        is_skill_md = p.name == "SKILL.md"

        # (2) embedded secrets — every file.
        for rx, label in _SECRET_PATTERNS:
            if rx.search(text):
                findings.append(f"{rel}: embeds a {label}")

        # (4)+(5) SKILL.md description + body size — every bundle.
        if is_skill_md:
            desc = _read_description(text)
            if desc is not None and len(desc) > _DESC_MAX:
                findings.append(
                    f"{rel}: description is {len(desc)} chars (>{_DESC_MAX}); the skill "
                    "index truncates it — keep the router trigger sharp and ≤60"
                )
            if len(text) > _BODY_HARD_MAX:
                findings.append(f"{rel}: {len(text)} chars exceeds the native hard cap "
                                f"of {_BODY_HARD_MAX}")
            elif len(text) > _BODY_MAX:
                findings.append(
                    f"{rel}: {len(text)} chars (>{_BODY_MAX}) — split detail into "
                    "references/ (native authoring rule); a fat body sits in context "
                    "on every load"
                )

        # (10) published-copy hygiene — Talent only; scans EVERY line (incl. comments
        # and docstrings, where the leaks hide), with a `lint-ok:` per-line escape.
        if is_talent:
            for ln, line in enumerate(text.splitlines(), 1):
                if _LINT_OK in line:
                    continue
                for rx, label in _INTERNAL_ARTIFACTS:
                    if rx.search(line):
                        findings.append(f"{rel}:{ln}: published-copy leak — {label}")

        # (8) first-run must live in references/, not a SKILL.md body — Talent only.
        if is_talent and is_skill_md and _FIRSTRUN_HEADING.search(text):
            findings.append(
                f"{rel}: a '## First-run setup' section in the body — move it to "
                "references/first-run.md (pulled only when selfcheck = NOT-READY)"
            )

        in_fence = False  # command-hygiene only fires inside ``` fenced code blocks
        for ln, line in enumerate(text.splitlines(), 1):
            if is_md and line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if _is_comment_line(line):  # a comment / blockquote documents, never runs
                continue
            # (3) hardcoded Telegram id in an assignment — every file.
            if _ID_ASSIGN.search(line):
                findings.append(
                    f"{rel}:{ln}: hardcodes a Telegram id in a routing/config "
                    "assignment (resolve ids at runtime, never bake them)"
                )

            # (6)+(7) command hygiene — Talent, only inside a fenced code block (where
            # the agent copies commands from). An inline-backtick MENTION of an
            # anti-pattern in prose ("never run `python3 -c`") is guidance, not a
            # runnable command, so it is exempt.
            if is_talent and is_md and in_fence:
                for rx, label in _APPROVAL_TRIPWIRES:
                    if rx.search(line):
                        findings.append(f"{rel}:{ln}: {label}")
                if _CREATE_TABLE.search(line):
                    findings.append(
                        f"{rel}:{ln}: inline CREATE TABLE — the schema lives once in "
                        "scripts/*.sql (run via `sqlite3 db < scripts/init.sql`); "
                        "document columns in prose, not DDL"
                    )
    return findings


def _skill_md_texts(bundle: Path) -> list[str]:
    """Every SKILL.md body in the bundle (umbrella + child skills); pycache skipped."""
    return [
        p.read_text(errors="ignore")
        for p in sorted(bundle.rglob("SKILL.md"))
        if not _SKIP_DIRS & set(p.parts)
    ]


def checklist_warnings(bundle: Path) -> list[str]:
    """SOFT, non-blocking checklist-first signals (D85) — kept OUT of ``lint_bundle`` so
    the FAIL gate is untouched. Covers every skill the weak Flash tier runs (a Talent OR
    an infra-default operational skill); a bundle with no SKILL.md (shared assets) is
    exempt. Returns [] for a clean bundle."""
    texts = _skill_md_texts(bundle)
    if not texts:
        return []
    blob = "\n".join(texts)
    warnings: list[str] = []
    has_shape = bool(
        _TRIAGE.search(blob)
        or _DISPATCH_ROW.search(blob)
        or len(_ORDERED_ITEM.findall(blob)) >= 3
    )
    if not has_shape:
        warnings.append(
            "no checklist-first shape in any SKILL.md (a master triage, a skill-map "
            "dispatch table, or a numbered protocol) — author every task as a verifiable "
            "do-list, not prose (the airline-pilot bar, D85)"
        )
    # Negative guardrails: Talent-only — a mechanical infra skill keeps its safety in code.
    if (bundle / "required_artifacts.yaml").is_file() and not _NEGATIVE.search(blob):
        warnings.append(
            "a Talent with no negative guardrails (never/don't/avoid) in any SKILL.md — "
            "state the hard prohibitions, placed last so the weak model reads them most "
            "recently (D85)"
        )
    warnings += _selector_twin_warnings(bundle)  # (17, soft) manifest with no doc_twin
    warnings += _summary_check_warnings(bundle)  # (soft) no pinned snapshot / no page check
    return warnings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Talent upgrade-safety lint (D53 check 12)")
    ap.add_argument("bundles", nargs="+", help="bundle directories to lint")
    ap.add_argument("--against", default=None,
                    help="a prior bundle dir to check version/migration coherence against "
                         "(single bundle only; CI/at-delivery passes the merge-base copy)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    report: dict[str, list[str]] = {}
    warns: dict[str, list[str]] = {}
    ok = True
    for b in args.bundles:
        bp = Path(b)
        violations = lint_bundle(bp)
        report[bp.name] = violations
        warns[bp.name] = checklist_warnings(bp)  # soft (D85) — does NOT affect exit code
        if violations:
            ok = False

    # Cross-version coherence (a new migration forces a bump; a shipped id is never
    # renamed/renumbered). Needs the prior bundle state — passed via --against.
    if args.against and len(args.bundles) == 1:
        bp = Path(args.bundles[0])
        prior = Path(args.against)
        coh = check_upgrade_coherence(
            {"version": read_profile_version(prior), "migration_ids": migration_ids(prior)},
            {"version": read_profile_version(bp), "migration_ids": migration_ids(bp)},
        )
        report[bp.name] = report.get(bp.name, []) + coh
        if coh:
            ok = False

    # Cross-bundle sub-skill uniqueness (cross-bundle gate). Hermes resolves skills by BARE
    # directory name across the whole delivered tree and REFUSES a name matching more
    # than one dir — so two bundles each shipping e.g. `onboarding/` break every
    # dual-Talent tenant (the 2026-07-10 travel-intake incident). Sub-skill dir names
    # must be globally unique across the linted set; prefix with the Talent's domain.
    if len(args.bundles) > 1:
        owners: dict[str, list[str]] = {}
        for b in args.bundles:
            bp = Path(b)
            for md in sorted(bp.rglob("SKILL.md")):
                sub = md.parent
                if sub == bp or any(part.startswith(".") for part in sub.parts):
                    continue
                owners.setdefault(sub.name, []).append(f"{bp.name}/{sub.relative_to(bp)}")
        for name, paths in sorted(owners.items()):
            if len(paths) > 1:
                ok = False
                for p in paths:
                    bundle = p.split("/", 1)[0]
                    report.setdefault(bundle, []).append(
                        f"cross-bundle sub-skill name collision: {name!r} also shipped by "
                        f"{[q for q in paths if not q.startswith(bundle + '/')]} — bare-name "
                        f"skill lookup refuses duplicates; rename with a Talent prefix")

    if args.json:
        print(json.dumps({"ok": ok, "violations": report, "warnings": warns}, indent=2))
    else:
        for name, violations in report.items():
            if violations:
                print(f"FAIL {name}:")
                for v in violations:
                    print(f"  - {v}")
            else:
                print(f"PASS {name}")
            for w in warns[name]:
                print(f"  WARN: {w}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
