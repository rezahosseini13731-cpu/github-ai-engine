import re

from app.offline_core.models import TaskAction, TaskRequest

_APPROVAL_ACTIONS: dict[TaskAction, str] = {
    TaskAction.WRITE_FILES: "file changes require owner approval",
    TaskAction.EXTERNAL_SIDE_EFFECT: "external side effects require owner approval",
    TaskAction.MERGE: "merging requires owner approval",
    TaskAction.DEPLOY: "deployment requires owner approval",
    TaskAction.DELETE_DATA: "data deletion requires owner approval",
    TaskAction.DATABASE_MIGRATION: "database migrations require owner approval",
}
_SENSITIVE_TERMS = (
    "merge", "deploy", "release", "production", "delete", "drop database",
    "rotate secret", "revoke token", "implement", "edit", "modify", "update", "write", "create file", "change file",
    "ادغام", "انتشار", "استقرار", "پیاده‌سازی", "ویرایش", "تغییر فایل", "نوشتن فایل", "ایجاد فایل",
    "محیط عملیاتی", "حذف", "مهاجرت دیتابیس", "تغییر دیتابیس",
    "کلید محرمانه", "ابطال دسترسی",
)


def approval_reasons(request: TaskRequest) -> tuple[str, ...]:
    """Return deterministic approval reasons; this function never grants access."""
    reasons: list[str] = []
    action_reason = _APPROVAL_ACTIONS.get(request.action)
    if action_reason:
        reasons.append(action_reason)
    text = f"{request.title} {request.description}".casefold()
    matched = [term for term in _SENSITIVE_TERMS if re.search(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", text)]
    if matched:
        reasons.append(
            "request mentions sensitive or consequential operations: "
            + ", ".join(matched)
        )
    return tuple(dict.fromkeys(reasons))
