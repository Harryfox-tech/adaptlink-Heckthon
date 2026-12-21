"""Company-scoped reporting used by enterprise routes.

Channel, school affiliation and partnership records have no company-owned source
yet. Those responses stay empty instead of inferring them from platform simulations.
"""

from datetime import datetime, timedelta, timezone

from app.schemas.enterprise import (
    EnterpriseAnalyticsResponse,
    EnterpriseDashboardResponse,
    EnterpriseFunnelItem,
    EnterpriseJobsCenterResponse,
    EnterpriseMetricItem,
    EnterprisePartnershipsResponse,
    EnterpriseWarningItem,
    JobTemplateItem,
)
from app.services.application_service import list_enterprise_applications
from app.services.enterprise_service import list_jobs


def _company_applications(company_id: str) -> list[dict]:
    items: list[dict] = []
    while True:
        page = list_enterprise_applications(company_id=company_id, limit=200, offset=len(items))
        items.extend(page)
        if len(page) < 200:
            return items


def get_company_dashboard(company_id: str) -> EnterpriseDashboardResponse:
    applications = _company_applications(company_id)
    jobs = list_jobs(company_id=company_id)
    interviewing = sum(1 for item in applications if item["status"] in {"面试中", "已约面试", "interviewing"})
    offered = sum(1 for item in applications if item["status"] in {"已录用", "offer", "offered"})
    month_start = datetime.now(timezone.utc) - timedelta(days=30)
    recent = sum(1 for item in applications if _recent_application(item.get("applied_at"), month_start))
    return EnterpriseDashboardResponse(
        metrics=[
            EnterpriseMetricItem(title="在招岗位", value=str(len(jobs)), delta="", hint="当前企业开放的岗位"),
            EnterpriseMetricItem(title="收到投递", value=str(len(applications)), delta=f"近30天 {recent}", hint="当前企业收到的投递记录"),
            EnterpriseMetricItem(title="面试中", value=str(interviewing), delta="", hint="当前企业投递状态"),
            EnterpriseMetricItem(title="已录用", value=str(offered), delta="", hint="当前企业投递状态"),
        ],
        warnings=[] if applications else [EnterpriseWarningItem(message="当前企业尚无投递记录。")],
        funnel=[
            EnterpriseFunnelItem(stage="投递", value=len(applications)),
            EnterpriseFunnelItem(stage="面试中", value=interviewing),
            EnterpriseFunnelItem(stage="已录用", value=offered),
        ],
        gap_words=[],
    )


def _recent_application(value: object, cutoff: datetime) -> bool:
    if not value:
        return False
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed >= cutoff
    except ValueError:
        return False


def get_company_jobs_center(company_id: str) -> EnterpriseJobsCenterResponse:
    jobs = list_jobs(company_id=company_id)
    skills = list(dict.fromkeys(skill for job in jobs for skill in job.required_skills))[:8]
    weight = round(1 / len(skills), 2) if skills else 0
    return EnterpriseJobsCenterResponse(
        templates=[JobTemplateItem(name=job.title, dept="本企业岗位", use_count="在招") for job in jobs],
        default_weights={skill: weight for skill in skills},
        default_required_skills=skills,
    )


def get_company_analytics(company_id: str) -> EnterpriseAnalyticsResponse:
    return EnterpriseAnalyticsResponse(channel_rows=[], heat_rows=[], gap_trend={})


def get_company_partnerships(company_id: str) -> EnterprisePartnershipsResponse:
    return EnterprisePartnershipsResponse(schools=[], activities=[])
