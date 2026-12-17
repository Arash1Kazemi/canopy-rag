"""Command-line preparation and retrieval of Phase 11 transfer packages."""
import sys
from contextlib import closing
from uuid import uuid4

from .cli_judge import make_language_model, read_text
from .cli_rag import DEFAULT_LLM_ID, guarded, utc_now
from .infrastructure.project_db import migrate
from .infrastructure.sqlite_judging import SqliteJudgeRepository
from .infrastructure.sqlite_transfers import latest_transfer, save_transfer
from .judging.judge import JudgeService
from .judging.rubric import DEFAULT_RUBRIC
from .judging.threshold import threshold_policy_from_hierarchy
from .rag_wiring import load_hierarchy
from .shared.kernel import DomainError
from .workflows.judge_prompts import DEFAULT_JUDGE_PROMPT, load_judge_prompt
from .workflows.transfers import prepare_transfer, transfer_parent


def cmd_prepare(args):
    content = read_text(args.text, "draft")
    source = read_text(args.source, "source")
    if not content.strip() or not source.strip() or not args.request.strip():
        raise DomainError("preparing a transfer requires a draft, evidence and a request")
    db = migrate(args.db)
    hierarchy = load_hierarchy(db)
    parent = transfer_parent(hierarchy, args.node)
    policy = threshold_policy_from_hierarchy(hierarchy)
    policy.threshold_for(parent.layer.value)
    run_id = f"transfer-{uuid4().hex}"
    prompt = load_judge_prompt(args.prompt)
    with closing(SqliteJudgeRepository(db)) as repository:
        judge = JudgeService(make_language_model(args), repository, DEFAULT_RUBRIC, prompt, policy, utc_now)
        package = prepare_transfer(hierarchy, judge, args.node, content, source=source, request=args.request,
                                   run_id=run_id, source_ref=str(args.source))
    save_transfer(db, package)
    print(f"{package.run_id} {package.source_node_id} -> {package.target_node_id}")
    if package.ready:
        print(f"Ready for parent retrieval. Lowest score {package.lowest_score}/20.")
    else:
        print(f"Held. {package.hold_reason}")
    return 0


def cmd_latest(args):
    db = migrate(args.db)
    hierarchy = load_hierarchy(db)
    parent = transfer_parent(hierarchy, args.node)
    if str(parent.node_id) != args.parent:
        raise DomainError(f"node {args.parent} is not the direct parent of {args.node}")
    policy = threshold_policy_from_hierarchy(hierarchy)
    layer = parent.layer.value
    package, fallback = latest_transfer(db, args.node, args.parent, policy.detail_level_for(layer),
                                        policy.threshold_for(layer).min_score)
    if package is None:
        print("No eligible transfer package.", file=sys.stderr)
        return 1
    if fallback:
        print("The newest package is ineligible. Returning the latest eligible package.", file=sys.stderr)
    print(package.content, end="" if package.content.endswith("\n") else "\n")
    return 0


def add_transfer_commands(sub):
    prepare = sub.add_parser("prepare-transfer", help="judge a draft for its parent and save the result")
    prepare.add_argument("--node", required=True, help="source node ID")
    prepare.add_argument("--text", required=True, help="draft file in UTF-8")
    prepare.add_argument("--source", required=True, help="evidence file in UTF-8")
    prepare.add_argument("--request", required=True, help="what the parent requested")
    prepare.add_argument("--prompt", default=DEFAULT_JUDGE_PROMPT)
    prepare.add_argument("--llm", default=DEFAULT_LLM_ID)
    prepare.add_argument("--db", help="project database")
    prepare.set_defaults(run=guarded(cmd_prepare))

    latest = sub.add_parser("latest-transfer", help="read the latest eligible transfer for a direct parent")
    latest.add_argument("--node", required=True, help="source node ID")
    latest.add_argument("--parent", required=True, help="receiving node ID")
    latest.add_argument("--db", help="project database")
    latest.set_defaults(run=guarded(cmd_latest))
