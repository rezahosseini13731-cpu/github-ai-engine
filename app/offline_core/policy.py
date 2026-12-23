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
    "send email", "send message", "send notification", "publish", "post to", "upload", "submit",
    "execute command", "execute script", "run command", "run script", "restart service", "stop service",
    "start service", "install", "uninstall", "grant access", "revoke access", "change permissions",
    "create account", "disable account", "enable account", "transfer funds", "issue refund",
    "charge customer", "call external api", "trigger webhook",
    "ادغام", "انتشار", "استقرار", "پیاده‌سازی", "ویرایش", "تغییر فایل", "نوشتن فایل", "ایجاد فایل",
    "محیط عملیاتی", "حذف", "مهاجرت دیتابیس", "تغییر دیتابیس",
    "کلید محرمانه", "ابطال دسترسی", "اعطای دسترسی", "لغو دسترسی", "تغییر مجوز",
    "ارسال ایمیل", "ارسال پیام", "ارسال اعلان", "بارگذاری", "آپلود", "ثبت سفارش",
    "پرداخت", "انتقال وجه", "بازپرداخت", "ایجاد حساب", "اجرای دستور", "اجرای اسکریپت",
    "راه‌اندازی مجدد سرویس", "توقف سرویس", "نصب", "حذف نصب", "فراخوانی API", "فعال‌سازی وب‌هوک",
)


def _matches_term(text: str, term: str) -> bool:
    """Match a whole word/phrase so unrelated words do not trigger policy."""
    return re.search(r"(?<!\\w)" + re.escape(term) + r"(?!\\w)", text) is not None


def approval_reasons(request: TaskRequest) -> tuple[str, ...]:
    """Return deterministic approval reasons; this function never grants access."""
    reasons: list[str] = []
    action_reason = _APPROVAL_ACTIONS.get(request.action)
    if action_reason:
        reasons.append(action_reason)
    text = f"{request.title} {request.description}".casefold()
    matched = [term for term in _SENSITIVE_TERMS if _matches_term(text, term)]
    if matched:
        reasons.append(
            "request mentions sensitive or consequential operations: "
            + ", ".join(matched)
        )
    return tuple(dict.fromkeys(reasons))
