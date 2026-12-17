"""Phase 11 CLI tests using real SQLite and scripted judge replies."""
from contextlib import closing
from dataclasses import replace
import sqlite3

import pytest

from judge_builders import reply
from rag_core import cli_transfers
from rag_core.__main__ import main
from rag_core.fakes import SequenceLanguageModel
from rag_core.infrastructure.sqlite_hierarchy import SqliteHierarchyRepository


@pytest.fixture
def transfer(tmp_path):
    draft = tmp_path / "draft.md"
    evidence = tmp_path / "source.md"
    evidence.write_text("The Transit Agency operates 135 buses.", encoding="utf-8")
    return draft, evidence, tmp_path / "project.sqlite"


def prepare(transfer, monkeypatch, content, *replies, node="N4"):
    draft, evidence, db = transfer
    draft.write_text(content, encoding="utf-8")
    model = SequenceLanguageModel(*replies)
    monkeypatch.setattr(cli_transfers, "make_language_model", lambda args: model)
    return main(["prepare-transfer", "--db", str(db), "--node", node, "--text", str(draft),
                 "--source", str(evidence), "--request", "Report the size of the fleet."])


def latest(transfer, parent="N1"):
    return main(["latest-transfer", "--db", str(transfer[2]), "--node", "N4", "--parent", parent])


def test_flagged_passing_repeat_holds_transfer_and_parent_gets_prior_package(transfer, monkeypatch, capsys):
    assert prepare(transfer, monkeypatch, "135 buses.", reply(18)) == 0
    capsys.readouterr()
    assert prepare(transfer, monkeypatch, "135 buses and 40 more planned.", reply(20),
                   reply(20, unsupported_claims=["40 more planned"])) == 0
    assert "Human review required" in capsys.readouterr().out
    assert latest(transfer) == 0
    captured = capsys.readouterr()
    assert captured.out == "135 buses.\n"
    assert "Returning the latest eligible package" in captured.err

    with closing(sqlite3.connect(transfer[2])) as db:
        assert db.execute(
            """SELECT target_node_id, detail_level, lowest_score, hold_reason
               FROM transfer_packages ORDER BY rowid DESC LIMIT 1"""
        ).fetchone() == ("N1", "managerial", 20, "Human review required for reported unsupported claims.")
        assert db.execute("SELECT COUNT(*) FROM judge_scores").fetchone() == (4,)

    assert prepare(transfer, monkeypatch, "Fleet size: 135 buses.", reply(19)) == 0
    capsys.readouterr()
    assert latest(transfer) == 0
    captured = capsys.readouterr()
    assert captured.out == "Fleet size: 135 buses.\n" and captured.err == ""


@pytest.mark.parametrize(("bad_reply", "reason"), [
    (reply(17), "fell below"),
    ("not JSON", "invalid score"),
    (reply(20, unsupported_claims=["unverified purchase"]), "Human review required"),
])
def test_ineligible_first_attempt_yields_no_package(transfer, monkeypatch, capsys, bad_reply, reason):
    assert prepare(transfer, monkeypatch, "Held draft.", reply(20), bad_reply) == 0
    assert reason in capsys.readouterr().out
    assert latest(transfer) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "No eligible transfer package" in captured.err


def test_transfer_goes_to_direct_parent_only_and_uses_current_threshold(transfer, monkeypatch, capsys):
    assert prepare(transfer, monkeypatch, "135 buses.", reply(18)) == 0
    capsys.readouterr()
    assert latest(transfer, parent="N0") == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "direct parent" in captured.err

    with closing(SqliteHierarchyRepository(transfer[2])) as repository:
        hierarchy = repository.load()
        layer = hierarchy.layer_definition(1)
        hierarchy.set_layer_rule(1, replace(layer.rule, min_judge_score=19))
        repository.save(hierarchy)
    assert latest(transfer) == 1
    assert capsys.readouterr().out == ""


def test_root_has_no_transfer_target(transfer, monkeypatch, capsys):
    assert prepare(transfer, monkeypatch, "Council draft.", reply(20), node="N0") == 2
    assert "has no parent" in capsys.readouterr().err
