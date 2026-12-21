from enum import StrEnum


class TaskStatus(StrEnum):
    QUEUED = "queued"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    RUNNING = "running"
    QA = "qa"
    SECURITY_REVIEW = "security_review"
    PR_READY = "pr_ready"
    AWAITING_OWNER_REVIEW = "awaiting_owner_review"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


ALLOWED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.QUEUED: frozenset({TaskStatus.PLANNING, TaskStatus.CANCELLED}),
    TaskStatus.PLANNING: frozenset({
        TaskStatus.AWAITING_APPROVAL, TaskStatus.FAILED, TaskStatus.CANCELLED,
    }),
    TaskStatus.AWAITING_APPROVAL: frozenset({
        TaskStatus.APPROVED, TaskStatus.REJECTED, TaskStatus.PLANNING, TaskStatus.CANCELLED,
    }),
    TaskStatus.APPROVED: frozenset({TaskStatus.RUNNING, TaskStatus.CANCELLED}),
    TaskStatus.RUNNING: frozenset({
        TaskStatus.QA, TaskStatus.FAILED, TaskStatus.CANCELLED,
    }),
    TaskStatus.QA: frozenset({TaskStatus.SECURITY_REVIEW, TaskStatus.FAILED, TaskStatus.CANCELLED}),
    TaskStatus.SECURITY_REVIEW: frozenset({TaskStatus.PR_READY, TaskStatus.FAILED, TaskStatus.CANCELLED}),
    TaskStatus.PR_READY: frozenset({
        TaskStatus.AWAITING_OWNER_REVIEW, TaskStatus.FAILED, TaskStatus.CANCELLED,
    }),
    TaskStatus.AWAITING_OWNER_REVIEW: frozenset({
        TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED,
    }),
    TaskStatus.REJECTED: frozenset(),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


_SYSTEM_ONLY_TARGETS = frozenset({
    TaskStatus.PLANNING,
    TaskStatus.AWAITING_APPROVAL,
    TaskStatus.PLANNING,
    TaskStatus.APPROVED,
    TaskStatus.REJECTED,
    TaskStatus.RUNNING,
    TaskStatus.QA,
    TaskStatus.SECURITY_REVIEW,
    TaskStatus.PR_READY,
    TaskStatus.AWAITING_OWNER_REVIEW,
    TaskStatus.COMPLETED,
})
