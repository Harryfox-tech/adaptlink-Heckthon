"""One student's saved jobs and next independent practice. No LLM or shared learner state."""
from urllib.parse import urlencode

from fastapi import HTTPException

from app.core.config import get_settings
from app.services.application_service import get_open_job_for_application, get_resume_draft
from app.services.growth_model import growth
from app.services.recommendation_service import _resume_covers, new_opportunities
from app.services.job_ranker import normalize
from app.services.simulator_v2_custom import ABILITIES
from app.services.simulator_v2_repository import repository


def set_preference(owner, job_id, value):
    with repository.connection() as conn:
        if value == "clear":
            conn.execute("DELETE FROM app_student_job_preferences WHERE owner_id=%s AND job_id=%s",
                         (owner, job_id))
        else:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("job-prefs:" + owner,))
            if not conn.execute("SELECT 1 FROM app_enterprise_jobs WHERE job_id=%s AND status='open' FOR SHARE",
                                (job_id,)).fetchone():
                raise HTTPException(409, "该岗位已停止招聘")
            n = conn.execute("""SELECT count(*) AS n FROM app_student_job_preferences p JOIN app_enterprise_jobs j
                            ON p.job_id=j.job_id WHERE p.owner_id=%s AND j.status='open' AND p.job_id<>%s""",
                             (owner, job_id)).fetchone()["n"]
            if n >= 100:
                raise HTTPException(409, "已标记 100 个在招岗位，请先取消部分标记")
            conn.execute("""INSERT INTO app_student_job_preferences(owner_id,job_id,preference)
                            VALUES (%s,%s,%s) ON CONFLICT (owner_id,job_id) DO UPDATE
                            SET preference=EXCLUDED.preference, updated_at=NOW()
                            WHERE app_student_job_preferences.preference <> EXCLUDED.preference""",
                         (owner, job_id, value))
    return {"saved": True}


def current_target(owner):
    with repository.connection() as conn:
        if not conn.execute("SELECT to_regclass('app_student_job_preferences') IS NOT NULL AND to_regclass('app_enterprise_jobs') IS NOT NULL AS prefs").fetchone()["prefs"]:
            return None
        row = conn.execute("""SELECT p.job_id FROM app_student_job_preferences p JOIN app_enterprise_jobs j
            ON j.job_id=p.job_id WHERE p.owner_id=%s AND p.preference='follow' AND j.status='open'
            ORDER BY p.updated_at DESC, p.job_id LIMIT 1""", (owner,)).fetchone()
        fresh = len(new_opportunities(conn, owner, dict_rows=True)) if row else 0
    if not row:
        return None
    result = plan_for_job(owner, row["job_id"])
    result.pop("training", None)
    result["new_jobs"] = fresh
    return result


PROMPTS = {
    "C-EVIDENCE": ("证据核验", "面试官追问团队成果中哪些由你完成。选一段经历，说明可以提供的原始记录与无法证明的部分。"),
    "C-PLAN": ("行动规划", "你要在一周内交付一份可以现场验收的作品。拆解先后顺序、资源限制和失败时的备用方案。"),
    "C-COMM": ("表达说服", "业务负责人认为你的技术选择成本太高。用对方能理解的语言比较方案，给出取舍。"),
    "C-REASON": ("信息分析", "两位同事对问题成因有相反的解释。列出可验证的假设，设计一个最低成本的区分办法。"),
    "C-COLLAB": ("协作协调", "协作方无法按原计划交付。说明依赖关系、交接标准和如何与相关方重新约定。"),
    "C-REFLECT": ("学习复盘", "原定方案在新环境中失效。分析前提变化，提出可验证的改进和迁移条件。"),
}


def practice_spec(job, resume, tracks, attempted=0):
    required = list(dict.fromkeys(s.strip() for s in job.required_skills if s.strip()))
    missing = [s for s in required if not _resume_covers(resume, s)]
    # Use one comparable track per criterion. Never pool difficulty or rubric versions.
    current = {t["skill"]: t for t in tracks if t["scenario"] == "custom-challenge"
               and t["difficulty"] == "applied" and t["version"] == "custom-1" and t["skill"] in PROMPTS}
    def priority(key):
        track = current.get(key)
        estimate = track and track["estimate"]
        relevant = ABILITIES[key]["label"] in required
        if not estimate:
            return 1.0 + .2 * relevant
        # Recheck uncertain/weak outcomes, but first collect evidence for unobserved skills.
        return .5 * estimate["forecast"][0] + estimate["information_bits"] + .2 * relevant

    focus = max(PROMPTS, key=priority)
    label, prompt = PROMPTS[focus]
    topics = missing or required or [job.title]
    topic = topics[attempted % len(topics)]
    constraints = [
        "说明还需要哪些信息，不虚构经历或结果。",
        "可用时间减半，指出必须保留的核验步骤。",
        "关键材料无法对外展示，请给出替代验证办法。",
        "两种方案只能试行一种，写出停止试行的条件。",
    ]
    goal = f"准备{job.title}，围绕「{topic}」练习{label}"[:1000]
    reason = "岗位列出，简历未提及" if topic in missing and resume else "岗位要求" if required else "岗位方向"
    return {"goal": goal, "topic": topic, "reason": reason, "label": label,
            "training": {"title": f"{job.title} · {label}"[:80],
                         "brief": f"练习情境（非企业原题）\n围绕「{topic}」完成任务。{prompt}"[:3000],
                         "material": ("岗位列出的技能：" + "、".join(required))[:8000] if required else "",
                         "focus": [focus], "constraints": constraints[(attempted // len(topics)) % len(constraints)],
                         "audience": "面试官", "difficulty": "applied", "action_limit": 6,
                         "format": "plan" if focus == "C-PLAN" else "case"}}


def plan_for_job(owner, job_id):
    try:
        job = get_open_job_for_application(job_id)
    except ValueError as exc:
        raise HTTPException(503, "暂时无法读取岗位") from exc
    if not job:
        raise HTTPException(404, "该岗位已停止招聘")
    base = {"job_id": job_id, "title": job.title, "company": job.company}
    if not get_settings().simulator_v2_enabled:
        return {**base, "action": "练习岗位", "url": "/student/simulators/job?" +
                urlencode({"target": job.title, "jobId": job_id})}
    with repository.connection() as conn:
        ongoing = conn.execute("""SELECT id FROM sim_v2_sessions WHERE owner_student_id=%s
            AND snapshot->>'practice_job_id'=%s AND status IN ('awaiting_student','processing','failed_retryable')
            ORDER BY updated_at DESC LIMIT 1""", (owner, job_id)).fetchone()
    if ongoing:
        return {**base, "action": "继续上次练习", "url": "/student/simulators/lab?" +
                urlencode({"session": ongoing["id"]})}
    rows = [r for r in repository.growth_rows(owner) if r.get("practice_job_id") == job_id]
    tracks = growth(rows)["tracks"]
    try:
        draft = get_resume_draft(owner)
    except ValueError:
        draft = None
    spec = practice_spec(job, normalize(draft.resume_text) if draft else "", tracks, len(rows))
    last = max((t["estimate"]["timeline"][-1] for t in tracks if t["estimate"]),
               key=lambda item: item["date"], default=None)
    return {**base, **spec, "previous_report": last and last["url"], "action": "练习" + spec["label"],
            "observations": sum(t["independent"] for t in tracks),
            "url": "/student/simulators/lab?" + urlencode({"practiceJob": job_id})}
