"""Central model registry imported by Alembic and database initialization."""

from app.admin.models import BackupRecord, CorrectionRequest, SystemSetting
from app.advocates.models import Advocate, AdvocateDocument
from app.appeals.models import Appeal
from app.audit.models import AuditEvent, SecurityEvent
from app.auth.models import User, UserSession
from app.candidates.models import Candidate
from app.complaints.models import Complaint
from app.elections.models import Election, ElectoralRollEntry, PublicNotice
from app.eligibility.models import EligibilityReview
from app.jurisdictions.models import ElectionRuleset, Jurisdiction
from app.nominations.models import Nomination
from app.notifications.models import Notification
from app.results.models import CertifiedResult, TallyRun
from app.scrutiny.models import Objection, ScrutinyReview
from app.simulations.models import SimulationInteractiveEvent, SimulationScenario
from app.users.models import (
    ElectionOfficer,
    Permission,
    Role,
    RolePermission,
    UserRoleAssignment,
)

__all__ = [
    "Advocate",
    "AdvocateDocument",
    "Appeal",
    "AuditEvent",
    "BackupRecord",
    "Candidate",
    "CertifiedResult",
    "Complaint",
    "CorrectionRequest",
    "Election",
    "ElectionOfficer",
    "ElectionRuleset",
    "ElectoralRollEntry",
    "EligibilityReview",
    "Jurisdiction",
    "Nomination",
    "Notification",
    "Objection",
    "Permission",
    "PublicNotice",
    "Role",
    "RolePermission",
    "ScrutinyReview",
    "SecurityEvent",
    "SimulationInteractiveEvent",
    "SimulationScenario",
    "SystemSetting",
    "TallyRun",
    "User",
    "UserRoleAssignment",
    "UserSession",
]
