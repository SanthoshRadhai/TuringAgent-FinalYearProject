"""Unit tests with miniature fixtures (no network)."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from frameview.adapters.asvs import ingest_asvs
from frameview.adapters.atomic import ingest_atomic
from frameview.adapters.attack import ingest_attack
from frameview.adapters.capec import ingest_capec
from frameview.adapters.metasploit import ingest_metasploit
from frameview.adapters.nuclei import ingest_nuclei
from frameview.adapters.wstg import ingest_wstg
from frameview.config import FrameViewConfig
from frameview.models import FrameDoc
from frameview.query import FrameQuery
from frameview.store import FrameStore
from frameview.sync import sync


def test_store_search_and_related(tmp_path: Path) -> None:
    db = tmp_path / "t.db"
    store = FrameStore(db)
    from frameview.models import FrameLink

    docs = [
        FrameDoc(
            id="attack:T1059.001",
            framework="attack",
            kind="technique",
            title="T1059.001 — PowerShell",
            summary="Adversaries may abuse PowerShell",
            body="PowerShell technique body",
            tags=["Windows"],
            links=[],
        ),
        FrameDoc(
            id="atomic:guid-1",
            framework="atomic",
            kind="atomic-test",
            title="T1059.001 — PowerShell Encoded",
            summary="Run encoded powershell",
            body="test body",
            tags=["windows"],
            links=[FrameLink(target_id="attack:T1059.001", rel="implements")],
        ),
    ]
    store.upsert_docs(docs)
    assert store.count() == 2
    hits = store.search("PowerShell")
    assert any(h.id == "attack:T1059.001" for h in hits)
    rel = store.related("attack:T1059.001")
    assert any(link.target_id == "atomic:guid-1" for link, _ in rel)


def test_query_show_bare_id(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    cfg = FrameViewConfig.load(home)
    store = FrameStore(cfg.db_path)
    store.upsert_docs(
        [
            FrameDoc(
                id="attack:T1190",
                framework="attack",
                kind="technique",
                title="T1190 — Exploit Public-Facing Application",
                summary="exploit",
                body="body",
            )
        ]
    )
    q = FrameQuery(store=store, cfg=cfg)
    assert q.show("T1190") is not None
    md = q.export_markdown("attack:T1190")
    assert md and "T1190" in md


def test_attack_adapter(tmp_path: Path) -> None:
    root = tmp_path / "attack"
    domain = root / "enterprise-attack"
    domain.mkdir(parents=True)
    bundle = {
        "type": "bundle",
        "objects": [
            {
                "type": "attack-pattern",
                "id": "attack-pattern--aaa",
                "name": "PowerShell",
                "description": "Abuse PowerShell",
                "external_references": [
                    {
                        "source_name": "mitre-attack",
                        "external_id": "T1059.001",
                        "url": "https://attack.mitre.org/techniques/T1059/001",
                    }
                ],
                "x_mitre_platforms": ["Windows"],
            },
            {
                "type": "x-mitre-tactic",
                "id": "x-mitre-tactic--bbb",
                "name": "Execution",
                "description": "Tactic",
                "external_references": [
                    {"source_name": "mitre-attack", "external_id": "TA0002"}
                ],
            },
            {
                "type": "relationship",
                "id": "relationship--ccc",
                "relationship_type": "subtechnique-of",
                "source_ref": "attack-pattern--aaa",
                "target_ref": "x-mitre-tactic--bbb",
            },
        ],
    }
    (domain / "enterprise-attack.json").write_text(json.dumps(bundle), encoding="utf-8")
    docs = list(ingest_attack(root))
    assert any(d.id == "attack:T1059.001" for d in docs)
    assert any(d.kind == "tactic" for d in docs)


def test_capec_adapter(tmp_path: Path) -> None:
    root = tmp_path / "capec"
    root.mkdir()
    bundle = {
        "objects": [
            {
                "type": "attack-pattern",
                "id": "attack-pattern--cap1",
                "name": "SQL Injection",
                "description": "Related to T1190 technique somehow T1190",
                "external_references": [
                    {"source_name": "capec", "external_id": "CAPEC-66"},
                    {
                        "source_name": "mitre-attack",
                        "external_id": "T1190",
                        "url": "https://attack.mitre.org/techniques/T1190",
                    },
                ],
            }
        ]
    }
    (root / "capec.json").write_text(json.dumps(bundle), encoding="utf-8")
    docs = list(ingest_capec(root))
    assert len(docs) == 1
    assert docs[0].id == "capec:CAPEC-66"
    assert any(l.target_id == "attack:T1190" for l in docs[0].links)


def test_atomic_adapter(tmp_path: Path) -> None:
    root = tmp_path / "atomic"
    tech = root / "atomics" / "T1059.001"
    tech.mkdir(parents=True)
    data = {
        "attack_technique": "T1059.001",
        "display_name": "PowerShell",
        "atomic_tests": [
            {
                "name": "Encoded PowerShell",
                "description": "Run encoded command",
                "auto_generated_guid": "abc-123",
                "supported_platforms": ["windows"],
                "executor": {"name": "powershell", "command": "powershell -enc XXX"},
            }
        ],
    }
    (tech / "T1059.001.yaml").write_text(yaml.dump(data), encoding="utf-8")
    docs = list(ingest_atomic(root))
    assert any(d.id == "atomic:abc-123" for d in docs)
    test = next(d for d in docs if d.id == "atomic:abc-123")
    assert test.links[0].target_id == "attack:T1059.001"


def test_nuclei_adapter(tmp_path: Path) -> None:
    root = tmp_path / "nuclei"
    path = root / "http" / "cves" / "2021" / "CVE-2021-44228.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        yaml.dump(
            {
                "id": "CVE-2021-44228",
                "info": {
                    "name": "Log4j RCE",
                    "severity": "critical",
                    "description": "Apache Log4j CVE-2021-44228",
                    "tags": "cve,rce",
                    "classification": {"cve-id": "CVE-2021-44228", "cwe-id": "CWE-502"},
                },
            }
        ),
        encoding="utf-8",
    )
    docs = list(ingest_nuclei(root))
    assert docs[0].id == "nuclei:CVE-2021-44228"
    assert "severity:critical" in docs[0].tags


def test_nuclei_adapter_under_dot_home(tmp_path: Path) -> None:
    """Regression: ~/.frameview path must not skip all templates."""
    home = tmp_path / ".frameview" / "sources" / "nuclei"
    path = home / "http" / "test.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        yaml.dump({"id": "dot-home-test", "info": {"name": "Dot Home", "severity": "info"}}),
        encoding="utf-8",
    )
    docs = list(ingest_nuclei(home))
    assert len(docs) == 1
    assert docs[0].id == "nuclei:dot-home-test"


def test_wstg_adapter(tmp_path: Path) -> None:
    root = tmp_path / "wstg"
    cl = root / "checklists"
    cl.mkdir(parents=True)
    (cl / "checklist.json").write_text(
        json.dumps(
            {
                "categories": {
                    "Information Gathering": {
                        "id": "WSTG-INFO",
                        "tests": [
                            {
                                "id": "WSTG-INFO-01",
                                "name": "Search Engine Discovery",
                                "Objectives": ["Find leaked info"],
                                "Reference": "https://owasp.org/example",
                            }
                        ],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    docs = list(ingest_wstg(root))
    assert docs[0].id == "wstg:WSTG-INFO-01"


def test_asvs_adapter(tmp_path: Path) -> None:
    root = tmp_path / "asvs"
    root.mkdir()
    csv_path = root / "asvs.csv"
    csv_path.write_text(
        "item,requirement,l1,section\nV1.2.3,Verify that access control works,X,Architecture\n",
        encoding="utf-8",
    )
    docs = list(ingest_asvs(root))
    assert docs[0].id == "asvs:V1.2.3"


def test_metasploit_adapter(tmp_path: Path) -> None:
    root = tmp_path / "msf"
    mod = root / "modules" / "exploits" / "linux" / "http" / "example.rb"
    mod.parent.mkdir(parents=True)
    mod.write_text(
        """
class MetasploitModule < Msf::Exploit::Remote
  def initialize(info = {})
    super(update_info(info,
      'Name' => 'Example Exploit',
      'Description' => %q{This is an example module for CVE-2021-44228 testing.},
      'Rank' => ExcellentRanking,
      'References' => [ ['CVE', '2021', '44228'] ]
    ))
  end
end
""",
        encoding="utf-8",
    )
    docs = list(ingest_metasploit(root))
    assert len(docs) == 1
    assert docs[0].id == "metasploit:exploits/linux/http/example"
    assert "CVE-2021-44228" in docs[0].tags


def test_sync_skip_git(tmp_path: Path) -> None:
    home = tmp_path / "fv"
    cfg = FrameViewConfig.load(home)
    # Plant a tiny nuclei source
    nuc = cfg.source_path("nuclei")
    path = nuc / "test.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        yaml.dump(
            {
                "id": "test-template",
                "info": {"name": "Test", "severity": "info", "description": "hello"},
            }
        ),
        encoding="utf-8",
    )
    counts = sync(cfg, frameworks=["nuclei"], skip_git=True)
    assert counts["nuclei"] >= 1
    q = FrameQuery(cfg=cfg)
    assert q.stats()["total"] >= 1
