import re

from app.offline_core.models import AgentRole, Priority, TaskCategory, TaskPlan, TaskRequest
from app.offline_core.policy import approval_reasons

_RULES: tuple[tuple[TaskCategory, AgentRole, tuple[str, ...]], ...] = (
    (TaskCategory.SECURITY_REVIEW, AgentRole.SECURITY,
     ("security", "vulnerability", "secret", "credential", "credentials", "permission", "permissions",
      "auth", "authentication", "authenticate", "authorization",
      "امنیت", "آسیب‌پذیری", "رمز", "محرمانه", "مجوز", "دسترسی")),
    (TaskCategory.TESTING, AgentRole.QA,
     ("test", "tests", "pytest", "quality", "regression", "ci", "تست", "آزمایش",
      "خطاگیری", "کیفیت")),
    (TaskCategory.CODE_CHANGE, AgentRole.DEVELOPER,
     ("implement", "code", "refactor", "fix", "bug", "feature", "function",
      "پیاده‌سازی", "کدنویسی", "اصلاح کد", "باگ", "قابلیت")),
    (TaskCategory.PLANNING, AgentRole.PROJECT_MANAGER,
     ("plan", "planning", "estimate", "prioritize", "roadmap", "برنامه‌ریزی",
      "اولویت", "زمان‌بندی", "تقسیم وظیفه")),
    (TaskCategory.DOCUMENTATION, AgentRole.PROJECT_MANAGER,
     ("documentation", "readme", "docs", "manual", "مستندات", "راهنما")),
    (TaskCategory.ANALYSIS, AgentRole.PROJECT_MANAGER,
     ("analyze", "analysis", "compare", "match", "validate", "audit", "investigate", "incident", "outage", "troubleshoot",
      "تحلیل", "مقایسه", "تطبیق", "اعتبارسنجی", "بررسی", "حادثه", "اختلال", "عیب‌یابی", "قطعی")),
)
_URGENT_TERMS = ("outage", "critical", "data loss", "security breach",
                 "فوری", "قطعی", "از دست رفتن داده", "نشت اطلاعات")
_HIGH_TERMS = ("high priority", "urgent", "important", "مهم", "اولویت بالا")
_LOW_TERMS = ("low priority", "minor", "non-blocking", "کم‌اهمیت", "اولویت پایین")


def _contains_term(text: str, term: str) -> bool:
    """Match whole words/phrases; Persian terms may also be inflected in context."""
    if any("a" <= char <= "z" for char in term):
        return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text) is not None
    return term in text


def _classify(text: str) -> tuple[TaskCategory, AgentRole, tuple[str, ...]]:
    for category, role, keywords in _RULES:
        hits = tuple(keyword for keyword in keywords if _contains_term(text, keyword))
        if hits:
            return category, role, hits
    return TaskCategory.GENERAL, AgentRole.PROJECT_MANAGER, ()


def _priority(text: str) -> Priority:
    if any(_contains_term(text, term) for term in _URGENT_TERMS):
        return Priority.URGENT
    if any(_contains_term(text, term) for term in _HIGH_TERMS):
        return Priority.HIGH
    if any(_contains_term(text, term) for term in _LOW_TERMS):
        return Priority.LOW
    return Priority.NORMAL


def _missing_information(request: TaskRequest, category: TaskCategory) -> tuple[str, ...]:
    text = f"{request.title} {request.description}".casefold()
    missing: list[str] = []
    if category == TaskCategory.CODE_CHANGE and not any(
        _contains_term(text, term) for term in ("file", "files", "module", "modules", "screen", "screens", "فایل", "صفحه", "ماژول")
    ):
        missing.append("target file, module, or screen")
    if category == TaskCategory.TESTING and not any(
        _contains_term(text, term) for term in (
            "acceptance criteria", "expected result", "coverage", "معیار پذیرش",
            "نتیجه مورد انتظار", "دامنه تست",
        )
    ):
        missing.append("test scope or acceptance criteria")
    if len(request.description.strip()) < 20:
        missing.append("more detailed task context")
    return tuple(missing)


def plan_task(request: TaskRequest) -> TaskPlan:
    """Build an explainable plan without network, model, filesystem, or execution access."""
    text = f"{request.title} {request.description}".casefold()
    category, role, hits = _classify(text)
    approvals = approval_reasons(request)
    rationale = [
        f"matched category: {category.value}",
        f"assigned role: {role.value}",
    ]
    if hits:
        rationale.append("matched keywords: " + ", ".join(hits))
    else:
        rationale.append("no specialist rule matched; routed to project manager for triage")
    if approvals:
        rationale.append("execution is blocked pending owner approval")
    else:
        rationale.append("no approval rule matched; this is not authorization or execution permission")
    return TaskPlan(
        category=category,
        assigned_role=role,
        priority=_priority(text),
        approval_required=bool(approvals),
        approval_reasons=approvals,
        missing_information=_missing_information(request, category),
        rationale=tuple(rationale),
    )
