"""Prepare a transfer package for a node's direct parent."""
from dataclasses import dataclass

from ..shared.kernel import DomainError


@dataclass(frozen=True)
class TransferPackage:
    run_id: str
    source_node_id: str
    target_node_id: str
    detail_level: str
    content: str
    lowest_score: int | None
    hold_reason: str

    @property
    def ready(self):
        return not self.hold_reason


def transfer_parent(hierarchy, source_node_id):
    parent = hierarchy.parent(source_node_id)
    if parent is None:
        raise DomainError(f"node {source_node_id} has no parent to receive a transfer")
    return parent


def prepare_transfer(hierarchy, judge, source_node_id, content, *, source, request, run_id, source_ref):
    parent = transfer_parent(hierarchy, source_node_id)
    layer = parent.layer.value
    detail_level = judge.policy.detail_level_for(layer)
    result = judge.judge(content, layer, run_id=run_id, source=source, request=request, source_ref=source_ref)
    scores = result.scores
    lowest = min(score.total for score in scores) if all(score.parse_ok for score in scores) else None
    reason = ""
    if result.requires_human_review:
        reason = "Human review required for reported unsupported claims."
    elif lowest is None:
        reason = "A judge repeat returned an invalid score."
    elif not all(score.passed for score in scores):
        reason = "A judge repeat fell below the receiving layer's threshold."
    return TransferPackage(run_id, str(source_node_id), str(parent.node_id), detail_level, content, lowest, reason)
