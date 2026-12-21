"""Private longitudinal inference from versioned, independently observed V2 tasks."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from urllib.parse import urlencode

import numpy as np

from app.services.simulation_provenance import Provenance

VERSION = "ordinal-filter-v1"
# Fixed scale identification. Thresholds and time constants are hypotheses, not norms.
GRID = np.linspace(-5, 5, 201)
PRIOR = np.exp(-GRID ** 2 / 2)
PRIOR /= PRIOR.sum()
TAILS = 1 / (1 + np.exp(np.array([-.7, .7]) - GRID[:, None]))
LIKELIHOOD = np.column_stack((1 - TAILS[:, 0], TAILS[:, 0] - TAILS[:, 1], TAILS[:, 1]))
HALF_LIVES = np.array([14., 60., 180.])


def rps(prediction, level):
    """Normalized ranked probability score for three ordered categories."""
    return float(np.mean((prediction.cumsum()[:2] - (level <= np.arange(1, 3))) ** 2))


def infer(events, now):
    """Chronological power-prior filters. Update mixture weights only AFTER prediction."""
    posterior = np.tile(PRIOR, (len(HALF_LIVES), 1))
    weights = np.ones(len(HALF_LIVES)) / len(HALF_LIVES)
    counts = np.ones(3)
    errors, trajectory = [], []
    last = events[0]["at"]

    def discount(at):
        days = max(0, (at - last).total_seconds() / 86400)
        power = np.exp2(-days / HALF_LIVES)[:, None]
        density = PRIOR * np.power(posterior / PRIOR, power)
        return density / density.sum(axis=1, keepdims=True)

    for event in events:
        posterior = discount(event["at"])
        last = event["at"]
        level = event["level"]
        forecast = weights @ posterior @ LIKELIHOOD
        if trajectory:
            errors.append((rps(forecast, level), rps(counts / counts.sum(), level)))
        counts[level - 1] += 1
        joint = posterior * LIKELIHOOD[:, level - 1]
        evidence = joint.sum(axis=1)
        weights *= evidence
        weights /= weights.sum()
        posterior = joint / evidence[:, None]
        trajectory.append({"level": level, "date": last.astimezone(timezone(timedelta(hours=8))).date().isoformat(), "url": event["url"],
                           "key": sha256((event["report"] + ":" + event["id"]).encode()).hexdigest()})

    density = weights @ discount(now)
    forecast = density @ LIKELIHOOD
    # Expected reduction in latent ability entropy from one comparable observation.
    information = float(density @ (LIKELIHOOD * np.log2(LIKELIHOOD / forecast)).sum(axis=1))
    expected = LIKELIHOOD @ np.arange(1, 4)
    low, high = expected[np.searchsorted(density.cumsum(), [.05, .95])]
    replay = None
    if errors:
        model_loss, frequency_loss = np.mean(errors, axis=0)
        replay = {"n": len(errors), "rps": round(float(model_loss), 5),
                  "baseline_rps": round(float(frequency_loss), 5)}
    return {
        "mean": round(float(density @ expected), 2),
        "interval": [round(float(low), 2), round(float(high), 2)],
        "forecast": forecast.round(5).tolist(),
        "information_bits": round(information, 5),
        "time_weights": weights.round(5).tolist(),
        "timeline": trajectory[-8:],
        "replay": replay,
    }


def eligible(session):
    report = session.get("report")
    if (session["status"] not in {"completed", "inconclusive"} or not report
            or report.get("review_required") or not report.get("rubric_version")
            or session.get("protocol_version") != "v2"):
        return
    first = session.get("first_time") or report["created_at"]
    at = datetime.fromisoformat(first)
    if at.tzinfo is None:
        return
    criteria = {c["criterion_id"]: c for c in report["criteria"]}
    for obs in session["observations"]:
        criterion = criteria.get(obs["criterion_id"])
        if (not criterion or obs.get("review_required") or not obs.get("evidence_refs")
                or obs.get("level") not in (1, 2, 3) or obs["id"] not in criterion["observation_ids"]):
            continue
        try:
            prov = Provenance.model_validate(obs.get("provenance"))
        except ValueError:
            continue
        if (not {"actor_origin", "engine_origin", "protocol_version", "assistance"}.issubset(obs["provenance"])
                or prov.eligibility != obs.get("eligibility") or prov.assistance == "generated_answer"
                or prov.eligibility not in {"independent_observation", "assisted_observation"}):
            continue
        task = session.get("material") if obs["task_id"] == session.get("task_id") else session.get("initial_material")
        if not task:
            continue
        # A different goal alone must not turn identical supplied material into new evidence.
        if session["scenario_id"] == "custom-challenge" and task.startswith("【用户定制任务"):
            body = task.split("\n")[2:]
            if any(line.startswith(("情境：", "用户提供的材料：", "已给约束：")) for line in body):
                task = "\n".join(task.split("\n")[2:])
        fingerprint = sha256("".join(task.casefold().split()).encode()).hexdigest()
        scope = (session["scenario_id"], report["rubric_version"], criterion["criterion_id"],
                 session.get("difficulty") or "standard")
        yield scope, {"id": obs["id"], "report": report["id"], "session": session["session_id"],
                      "at": at, "task": fingerprint, "label": criterion["label"], "level": obs["level"],
                      "assisted": prov.assistance != "none", "revised": report.get("version", 1) > 1,
                      "url": "/student/simulators/lab?" + urlencode({"session": session["session_id"]})}


def growth(sessions, now=None):
    now = now or datetime.now(timezone.utc)
    groups = defaultdict(list)
    for session in sessions:
        # One independent observation per session and criterion. Never select by grade.
        latest = {}
        for key, item in eligible(session):
            if item["at"] <= now:
                latest[key, item["assisted"]] = item
        for (key, _), item in latest.items():
            groups[key].append(item)
    tracks = []
    for (scenario, version, skill, difficulty), items in groups.items():
        items.sort(key=lambda x: (x["at"], x["session"]))
        seen, events = set(), []
        for item in items:
            if not item["assisted"] and item["task"] not in seen:
                events.append(item)
            seen.add(item["task"])
        estimate = infer(events, now) if events else None
        if estimate and any(e["revised"] for e in events):
            # A correction observed later must never enter a retrospective accuracy claim.
            estimate["replay"] = None
        tracks.append({"skill": skill, "label": items[-1]["label"], "scenario": scenario,
                       "version": version, "difficulty": difficulty, "independent": len(events),
                       "assisted": sum(i["assisted"] for i in items),
                       "repeated": sum(not i["assisted"] for i in items) - len(events),
                       "source": items[-1]["session"], "estimate": estimate})
    tracks.sort(key=lambda t: (-(t["estimate"] or {"information_bits": 1})["information_bits"],
                               t["skill"], t["scenario"], t["version"], t["difficulty"]))
    return {"model": VERSION, "tracks": tracks, "window": len(sessions)}


def recommend(track):
    goal = "独立复测" + track["label"]
    params = {"scenario": track["scenario"], "mode": "diagnosis", "goal": goal, "source": track["source"]}
    if track["scenario"] == "custom-challenge":
        params["focus"] = track["skill"]
    reason = ("还缺少独立作答的依据，试试不看提示完成一道新题。" if not track["estimate"] else
              f"已记录 {track['independent']} 个不同任务的独立表现。按模型估计，再观察这项能力最能减少当前判断的不确定性。")
    if track["scenario"] == "custom-challenge":
        reason += "请换一组情境材料，保留训练难度。"
    return {"title": goal, "reason": reason,
            "source_url": "/student/simulators/lab?" + urlencode({"session": track["source"]}),
            "url": "/student/simulators/lab?" + urlencode(params)}
