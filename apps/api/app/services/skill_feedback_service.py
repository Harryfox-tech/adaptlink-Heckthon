"""Owner-bound skill reviews. Raw descriptions, employers and user profiles never enter this table."""
from contextlib import contextmanager
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import psycopg

from app.competition import skill_feedback as learning
from app.competition.market_profiles import PROFILES
from app.competition.research import SKILLS
from app.competition.skill_decisions import job_mentions
from app.competition.skill_model import VERSION, predict_fitted, review_order
from app.services.adaptation_service import WorkspaceStorageError
from app.services.decision_service import connect
from app.core.config import get_settings

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"
DDL = "\n".join((MIGRATIONS / name).read_text(encoding="utf-8") for name in
                ("010_skill_feedback.sql", "011_skill_feedback_observations.sql", "012_shared_skill_releases.sql"))
READY = """SELECT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid=to_regclass('app_skill_feedback')
            AND tgname='app_shared_skill_review_change' AND NOT tgisinternal)"""
REVIEW_COLUMNS = "document, anchors, candidates, preferred, other, observed, excluded"


@contextmanager
def storage():
    try:
        with connect() as conn:
            if not conn.execute(READY).fetchone()[0]:
                conn.execute("SELECT pg_advisory_xact_lock(674023119)")
                if not conn.execute(READY).fetchone()[0]:
                    conn.execute(DDL)
            yield conn
    except psycopg.Error as exc:
        raise WorkspaceStorageError("岗位标注存储暂时不可用，请重试。") from exc


def cohort(market, profile, scope):
    words = [(s["id"], s["label"], s.get("pattern")) for s in market["skills"]]
    space = learning.fingerprint([VERSION, profile, words, market["families"], scope.get("family")])
    vocab = SKILLS if profile == "digital" else PROFILES.get(profile, {}).get("skills", [])
    canonical = {key: (label, pattern) for key, label, pattern in vocab}
    shareable = all(key in canonical and label == canonical[key][0] and pattern in (None, canonical[key][1])
                    for key, label, pattern in words)
    return space, shareable


def _review_parser(market, fitted):
    @lru_cache(maxsize=512)
    def current_order(observed, excluded):
        return review_order(market, fitted, observed, excluded)

    def review(row):
        doc, anchors, pool, yes, no, observed, excluded = row
        if fitted is not None:
            anchors, pool = current_order(tuple(anchors if observed is None else observed),
                                          tuple(anchors if excluded is None else excluded))
        if yes in pool and no in pool:
            return learning.Review(doc, tuple(anchors), tuple(pool), yes, no)
        return None

    return review


def shared_examples(conn, space, market, fitted, *, owner="", role="", exclude="", local_docs=()):
    # Bound one contributor's influence and keep only explicitly authorized rows.
    records = conn.execute(f"""WITH contributors AS (
        SELECT owner_id, role FROM app_skill_feedback WHERE shared AND space=%s
        AND (owner_id, role)<>(%s,%s) AND document<>%s GROUP BY owner_id,role
        ORDER BY count(*) DESC,owner_id,role LIMIT 32)
        SELECT c.owner_id,c.role,r.* FROM contributors c CROSS JOIN LATERAL (
            SELECT {REVIEW_COLUMNS} FROM app_skill_feedback f WHERE f.shared AND f.space=%s
            AND f.owner_id=c.owner_id AND f.role=c.role AND document<>%s
            ORDER BY f.updated_at DESC, document LIMIT 48) r""",
        (space, owner, role, exclude, space, exclude)).fetchall()
    review = _review_parser(market, fitted)
    by_document = defaultdict(list)
    for row in records:
        if row[2] not in local_docs:
            label = review(row[2:])
            if label is not None:
                by_document[row[2]].append((row[:2], label))
    # Apply the contributor threshold *after* removing contradictory or duplicate
    # evidence, so unusable votes cannot unlock another account's contributions.
    donors = []
    for votes in by_document.values():
        if all(label == votes[0][1] for _, label in votes):
            donors.append(min(votes, key=lambda row: row[0]))
    for split in (False, True):
        contributors = {user for user, label in donors if learning.holdout(label.document) == split}
        if len(contributors) < learning.MIN_CONTRIBUTORS:
            return []
    return [label for _, label in donors]


def _published(conn, space, fitted, exclude):
    # A result must not serve weights trained on the very description being scored.
    record = conn.execute("""SELECT release FROM app_skill_shared_state WHERE space=%s AND training_id=%s
        AND NOT EXISTS (SELECT 1 FROM app_skill_feedback WHERE shared AND space=%s AND document=%s)""",
        (space, fitted.training_id, space, exclude)).fetchone()
    return learning.restore(record[0]) if record and record[0] else None


def load_model(owner, role, space, *, exclude="", market=None, fitted=None, published=False):
    with storage() as conn:
        own = conn.execute(f"""SELECT {REVIEW_COLUMNS} FROM app_skill_feedback
            WHERE owner_id=%s AND role=%s AND space=%s AND document<>%s
            ORDER BY updated_at DESC, document LIMIT 1200""", (owner, role, space, exclude)).fetchall()
        local = list(filter(None, map(_review_parser(market, fitted), own)))
        if published:
            shared = _published(conn, space, fitted, exclude)
            personal = learning.train(local)
            holdout = [r for r in local if learning.holdout(r.document)]
            if shared:
                wins, losses = learning.comparison(shared, personal, holdout)
                if len(holdout) < learning.MIN_VALIDATION or wins >= losses:
                    return shared
            return personal
        donors = shared_examples(conn, space, market, fitted, owner=owner, role=role, exclude=exclude,
                                 local_docs={row[0] for row in own})
    combined = learning.train(local + donors)
    if donors and combined.metrics["status"] == "active":
        # An improvement on all contributors can hide a regression for this account.
        check = [r for r in local if learning.holdout(r.document)]
        if len(check) >= learning.MIN_VALIDATION:
            original = sum(r.candidates.index(r.preferred) < r.candidates.index(r.other) for r in check)
            improved = 0
            for r in check:
                ranked = combined.order(r.anchors, r.candidates)
                improved += ranked.index(r.preferred) < ranked.index(r.other)
            if improved < original:
                return learning.train(local)
    if donors and combined.metrics["status"] != "active" and len(local) >= learning.MIN_TRAIN + learning.MIN_VALIDATION:
        local_model = learning.train(local)
        if local_model.metrics["status"] == "active":
            return local_model
    return combined


def _identity(owner, role, space, description):
    doc = learning.document_key(description)
    return doc, learning.fingerprint([owner, role, space, doc])


def available_model(owner, role, space, *, exclude="", market=None, fitted=None, pretrained=False):
    try:
        published = fitted is not None and pretrained and get_settings().skill_shared_training_enabled
        return load_model(owner, role, space, exclude=exclude, market=market, fitted=fitted, published=published)
    except WorkspaceStorageError:
        return learning.Reranker({}, {"status": "unavailable", "version": learning.VERSION})


def review_context(owner, role, space, description, inference, shareable):
    _, key = _identity(owner, role, space, description)
    with storage() as conn:
        row = conn.execute("""SELECT preferred,other,shared FROM app_skill_feedback
            WHERE owner_id=%s AND role=%s AND review_key=%s""", (owner, role, key)).fetchone()
    return {"key": key, "owner_id": owner, "can_share": shareable,
            "basis": learning.fingerprint([key, inference["training_id"], inference["anchors"], inference["review_candidates"]]),
            "saved": {"preferred":row[0], "other":row[1], "shared":row[2]} if row else None}


def save(owner, role, payload):
    from app.services.research_service import skill_inputs
    profile, scope = payload["market_profile"], payload["scope"]
    market, selection = skill_inputs(owner, role, payload["digest"], profile, scope)
    if selection is None:
        raise ValueError("请先识别岗位并生成可供反馈的候选技能。")
    space, shareable = cohort(market, profile, scope or {})
    doc, key = _identity(owner, role, space, payload["description"])
    if key != payload["key"] or (payload["shared"] and not shareable):
        raise ValueError("账号或专项已切换，请重新识别岗位后标注")
    # Reconstruct the actual base candidates server-side. Clients cannot supply
    # training features, frozen ranks, example counts or another owner's labels.
    mentions = job_mentions(market, payload["description"])
    result = predict_fitted(market, selection.fitted, mentions, review_pool=True)
    candidates = result.get("review_candidates", [])
    yes, no = payload["preferred"], payload["other"]
    if yes == no or yes not in candidates or no not in candidates:
        raise ValueError("请从本次候选中选择两项不同的技能")
    anchors = result["anchors"]
    observed = sorted({m["id"] for m in mentions if m["status"] != "非硬性要求"})
    excluded = sorted({m["id"] for m in mentions})
    if payload["basis"] != learning.fingerprint([key, result["training_id"], anchors, candidates]):
        raise ValueError("分析依据已经更新，请重新识别岗位")
    with storage() as conn:
        conn.execute("""INSERT INTO app_skill_feedback
            (owner_id,role,space,document,review_key,anchors,candidates,preferred,other,shared,observed,excluded)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(owner_id,role,space,document) DO UPDATE SET
            anchors=EXCLUDED.anchors,candidates=EXCLUDED.candidates,preferred=EXCLUDED.preferred,
            other=EXCLUDED.other,shared=EXCLUDED.shared,observed=EXCLUDED.observed,excluded=EXCLUDED.excluded,updated_at=NOW()
            WHERE (app_skill_feedback.anchors,app_skill_feedback.candidates,app_skill_feedback.preferred,
                   app_skill_feedback.other,app_skill_feedback.shared,app_skill_feedback.observed,app_skill_feedback.excluded) IS DISTINCT FROM
                  (EXCLUDED.anchors,EXCLUDED.candidates,EXCLUDED.preferred,EXCLUDED.other,EXCLUDED.shared,EXCLUDED.observed,EXCLUDED.excluded)""",
            (owner, role, space, doc, key, anchors, candidates, yes, no, payload["shared"], observed, excluded))
    return {"preferred": yes, "other": no, "shared": payload["shared"]}


def withdraw(owner, role, key):
    with storage() as conn:
        count = conn.execute("DELETE FROM app_skill_feedback WHERE owner_id=%s AND role=%s AND review_key=%s",
                             (owner, role, key)).rowcount
    return {"withdrawn": bool(count)}


def stop_sharing(owner, role, expected_owner):
    if expected_owner != owner:
        raise ValueError("当前账号已切换，请重新打开标注")
    with storage() as conn:
        count = conn.execute("""UPDATE app_skill_feedback SET shared=false
            WHERE owner_id=%s AND role=%s AND shared""", (owner, role)).rowcount
    return {"changed": count}
