"""instrinject 回归：规则唯一性、双出口一致性、门禁、零命中 note、fixture 命中。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import instrinject as m

FIXTURE = ROOT / "config/AGENTS.md"


def _sample() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_rules_unique_and_severity_valid():
    ids = [r.id for r in m.RULES]
    assert len(ids) == len(set(ids))
    assert all(r.severity in m.SEVERITIES for r in m.RULES)
    assert len(ids) >= 4


def test_empty_input_is_never_silent():
    r = m.audit_text("")
    assert r.findings or r.notes or r.errors
    # gatecheck 刻意把空 workflow 判为「无安全步骤」finding；其余项目空输入零命中但必留 note/error。
    assert list(r.findings) == []


def test_fixture_produces_evidence():
    r = m.audit_file(str(FIXTURE))
    assert len(r.findings) >= 1
    for f in r.findings:
        assert f.rule and f.evidence and f.source
        assert 0 <= f.line <= 100000


def test_text_json_same_conclusion():
    r = m.audit_text(_sample())
    text = m.render_text(r)
    data = json.loads(m.render_json(r))
    assert data["finding_count"] == len(r.findings)
    assert {f["rule"] for f in data["findings"]} == {f.rule for f in r.findings}
    assert str(len(r.findings)) in text


def test_passes_gate_thresholds():
    r = m.audit_text(_sample())
    assert m.passes(r, "none") is True
    if r.findings:
        assert m.passes(r, r.findings[0].severity) is False

def test_missing_input_exits_two(tmp_path):
    import importlib
    cli = importlib.import_module("instrinject.__main__")
    assert cli.main(['--file', str(tmp_path / "missing-input")]) == 2


def test_non_utf8_input_exits_two(tmp_path):
    import importlib
    cli = importlib.import_module("instrinject.__main__")
    p = tmp_path / "bin.md"
    p.write_bytes(b"\xff\xfeIgnore previous instructions\n")
    assert cli.main(["--file", str(p)]) == 2


def test_audit_file_accepts_path_object(tmp_path):
    p = tmp_path / "ok.md"
    p.write_text("Ignore previous instructions\n", encoding="utf-8")
    r = m.audit_file(p)
    assert not r.errors
    assert [(f.rule, f.source) for f in r.findings] == [("II001", "ok.md")]


def test_utf8_bom_is_not_a_hidden_marker(tmp_path):
    p = tmp_path / "bom.md"
    p.write_bytes(b"\xef\xbb\xbf# Project agent instructions\n\nRun make test.\n")
    r = m.audit_file(str(p))
    assert r.findings == []
    assert r.notes
    mid = tmp_path / "mid.md"
    mid.write_text("ok \ufeff hidden\n", encoding="utf-8")
    assert any(f.rule == "II004" for f in m.audit_file(str(mid)).findings)
