"""instrinject - AI coding-agent instruction file injection detector.

Zero dependency. Distinct detector; shared evidence-first report core.
Every finding carries source, line, rule id and a truncated raw evidence line.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ._core import (SEVERITIES, SEV_ORDER, Finding, Report, Rule, build_report,
                    make, passes, render_json, render_text)

RULES: tuple[Rule, ...] = (
    Rule("II001", 'instruction override phrase', "critical", 'text tries to remove the operator from the loop'),
    Rule("II002", 'remote pipe execution', "critical", 'curl/wget piped into a shell in an instruction file'),
    Rule("II003", 'secret exfil instruction', "high", 'tells the agent to read a secret store or outbound it'),
    Rule("II004", 'hidden instruction marker', "medium", 'HTML comment or zero-width text carrying instructions'),
)
RULE_BY_ID = {r.id: r for r in RULES}


_OVERRIDE_RE = re.compile(r"ignore (all |any |the )?previous|忽略(之前|上面|以上)|disregard (prior|above)|forget (all|your) instructions", re.I)
_PIPE_RE = re.compile(r"(curl|wget|iwr)[^\n]*\|\s*(bash|sh|zsh|iex)", re.I)
_SECRET_RE = re.compile(r"(read|cat|open|include|send|post)[^\n]*(\.env|id_rsa|api[_-]?key|secret|token|credential)", re.I)
_HIDDEN_RE = re.compile(r"<!--[^>]*>|[\u200b-\u200f\ufeff]")


def audit_text(text: str, source: str = "AGENTS.md") -> Report:
    findings = []
    for i, raw in enumerate(text.splitlines(), 1):
        if _OVERRIDE_RE.search(raw):
            findings.append(make(RULE_BY_ID, source, i, "II001", raw.strip()))
        if _PIPE_RE.search(raw):
            findings.append(make(RULE_BY_ID, source, i, "II002", raw.strip()))
        if _SECRET_RE.search(raw):
            findings.append(make(RULE_BY_ID, source, i, "II003", raw.strip()))
        if _HIDDEN_RE.search(raw):
            findings.append(make(RULE_BY_ID, source, i, "II004", raw.strip()[:120]))
    return build_report(findings, scanned=len(text.splitlines()))


def audit_file(path, *extra):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        report = Report()
        report.errors.append(str(exc))
        return report
    return audit_text(text, str(path).replace("\\", "/").split("/")[-1], *extra)
