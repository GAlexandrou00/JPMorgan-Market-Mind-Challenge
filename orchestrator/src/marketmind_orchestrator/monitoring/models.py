"""Typed monitoring contracts and stable canonical identities."""

from datetime import datetime, timezone
from typing import Literal, Any, Annotated
from zoneinfo import ZoneInfo
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from marketmind_orchestrator.runtime.store import version


def utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware timestamp required")
    return value.astimezone(timezone.utc)


def clock():
    return datetime.now(timezone.utc)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Record):
    source_id: str = Field(pattern=r"^[\w.-]{1,100}$")
    source_type: Literal["json", "text", "csv", "rss", "atom", "local_json"]
    url: str | None = None
    path: str | None = None
    pointer: list[str | int] = Field(default_factory=list)
    csv_column: str | None = None
    critical: bool = True
    authoritative: bool = False
    materiality_cue: str = ""
    min_interval_seconds: int = Field(default=60, ge=1)
    freshness_seconds: int | None = Field(default=None, gt=0)
    published_pointer: list[str | int] = Field(default_factory=list)
    enabled: bool = True

    @model_validator(mode="after")
    def location(self):
        if self.source_type == "local_json":
            if not self.path or self.url:
                raise ValueError("Local source needs a repository path only")
        elif not self.url or self.path:
            raise ValueError("HTTP source needs a URL only")
        if self.url:
            from urllib.parse import urlsplit, parse_qs

            parsed = urlsplit(self.url)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.fragment
                or parsed.port not in {None, 80, 443}
            ):
                raise ValueError("Public HTTP(S) source URL required")
            if {
                "access_token",
                "refresh_token",
                "api_key",
                "authorization",
                "password",
            } & {k.lower() for k in parse_qs(parsed.query)}:
                raise ValueError("Public sources cannot contain credential parameters")
        if self.source_type == "csv" and not self.csv_column:
            raise ValueError("CSV extraction requires an exact column")
        return self


class Catalyst(Record):
    id: str = Field(pattern=r"^[\w.-]{1,100}$")
    question_ids: list[str] = Field(min_length=1)
    event_name: str
    scheduled_at: AwareDatetime
    timezone: str
    source: str
    why_it_matters: str
    first_check_delay: int | None = Field(default=None, ge=0)
    follow_up_check: int | None = Field(default=None, ge=0)
    pre_event_offsets: list[int] = Field(default_factory=list)
    post_event_offsets: list[int] = Field(default_factory=list)
    check_at_event: bool = True
    status: Literal["scheduled", "cancelled", "completed"] = "scheduled"

    @field_validator("scheduled_at")
    @classmethod
    def aware(cls, value):
        utc(value)
        return value

    @field_validator("timezone")
    @classmethod
    def zone(cls, value):
        ZoneInfo(value)
        return value

    @model_validator(mode="after")
    def local_offset(self):
        if (
            self.scheduled_at.utcoffset()
            != self.scheduled_at.astimezone(ZoneInfo(self.timezone)).utcoffset()
        ):
            raise ValueError(
                "Catalyst offset must match its declared timezone at the event"
            )
        if any(x < 0 for x in self.pre_event_offsets + self.post_event_offsets):
            raise ValueError("Catalyst offsets must be nonnegative seconds")
        return self


class MonitoringSchedule(Record):
    schedule_id: str
    round_number: int = Field(ge=1)
    question_id: str
    schedule_kind: Literal[
        "STRUCTURED_POLL",
        "RECENT_WEB_SCAN",
        "DEEP_WEB_SWEEP",
        "CATALYST_CHECK",
        "PRELOCK_RECONCILIATION",
    ]
    enabled: bool = False
    timezone: str = "UTC"
    next_due_at: AwareDatetime | None
    interval_seconds: int | None = Field(default=None, gt=0)
    lookback_seconds: int | None = Field(default=None, gt=0)
    catch_up: Literal["coalesce", "skip"] = "coalesce"
    expires_at: AwareDatetime | None = None
    requires_plan_inference: bool = False
    catalyst_id: str | None = None
    config_version: str
    priority: int = 10

    @field_validator("next_due_at", "expires_at")
    @classmethod
    def times(cls, value):
        return utc(value) if value is not None else None


class SourceObservation(Record):
    source_id: str
    checked_at: AwareDatetime
    success: bool
    source_url: str | None = None
    published_at: AwareDatetime | None = None
    value: Any = None
    raw_fingerprint: str | None = None
    fingerprint: str | None = None
    status_code: int | None = None
    etag: str | None = None
    last_modified: str | None = None
    unchanged: bool = False
    error: str | None = None
    retry_after_seconds: int | None = None


class MonitoringEvidenceEvent(Record):
    schema_version: Literal[1] = 1
    event_id: str = Field(min_length=1)
    discovered_at: AwareDatetime
    published_at: AwareDatetime | None = None
    question_ids: list[Annotated[str, Field(pattern=r"^Q\d{2}$")]] = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_ref: str | None
    headline: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=16000)
    old_value: Any = None
    new_value: Any = None
    information_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    materiality: Literal["low", "medium", "high", "unclassified"] = "unclassified"
    status: Literal[
        "new", "incorporated", "reviewed_not_material", "superseded", "invalid"
    ] = "new"
    status_reason: str = Field(min_length=1)
    model_run_ref: str | None = None
    notes: Any = Field(default_factory=dict)

    @model_validator(mode="after")
    def publication(self):
        if self.published_at and utc(self.published_at) > utc(self.discovered_at):
            raise ValueError("Publication cannot follow discovery")
        return self


class SourceReference(Record):
    url: str
    title: str = Field(min_length=1)
    published_at: AwareDatetime | None = None
    citation: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=4000)


class MonitoringAssessment(Record):
    round_number: int = Field(ge=1)
    question_id: str = Field(pattern=r"^Q\d{2}$")
    information_cutoff: AwareDatetime
    status: Literal[
        "CLEAR", "NEW_NO_UPDATE_REQUIRED", "UPDATE_REQUIRED", "MONITORING_INCOMPLETE"
    ]
    evidence_event_ids: list[str]
    materiality: Literal["LOW", "MEDIUM", "HIGH"]
    what_changed: str = Field(max_length=6000)
    why_it_matters: str = Field(max_length=6000)
    affected_assumptions: list[str]
    affected_forecast_components: list[str]
    recommended_review_scope: list[str]
    catalysts_changed: list[str]
    unresolved_monitoring_gaps: list[str]
    source_references: list[SourceReference]
    confidence_in_monitoring_assessment: Literal["LOW", "MEDIUM", "HIGH"]

    @field_validator("information_cutoff")
    @classmethod
    def time(cls, value):
        value = utc(value)
        if value > clock():
            raise ValueError("Monitoring cutoff cannot be in the future")
        return value

    @model_validator(mode="after")
    def consistent(self):
        if self.status == "CLEAR" and self.evidence_event_ids:
            raise ValueError("New evidence requires explicit interpretation")
        if self.status in {"UPDATE_REQUIRED", "NEW_NO_UPDATE_REQUIRED"} and not (
            self.evidence_event_ids or self.source_references
        ):
            raise ValueError("New evidence needs provenance")
        if (
            self.status == "MONITORING_INCOMPLETE"
            and not self.unresolved_monitoring_gaps
        ):
            raise ValueError("Incomplete assessment needs coverage gaps")
        for ref in self.source_references:
            from urllib.parse import urlsplit

            if urlsplit(ref.url).scheme not in {"http", "https"}:
                raise ValueError("Only HTTP source references are displayable")
            if ref.published_at and utc(ref.published_at) > self.information_cutoff:
                raise ValueError("Evidence publication is newer than cutoff")
        return self

    @property
    def assessment_id(self):
        return version("monitoring-assessment-v1", self.model_dump(mode="json"))


class PendingMonitoringReview(Record):
    batch_id: str
    round_number: int
    question_id: str
    event_ids: list[str]
    cutoff: AwareDatetime
    originating_run: str
    reason: str
    status: str = "PENDING"


class MonitoringRun(Record):
    schema_version: Literal[1] = 1
    run_id: str = Field(min_length=1)
    scheduled_for: AwareDatetime | None
    started_at: AwareDatetime
    completed_at: AwareDatetime
    run_type: Literal[
        "regular_48h", "deep_7d", "final_reconciliation", "catalyst", "manual"
    ]
    time_window: dict[str, AwareDatetime]
    targeted_questions: list[str]
    completed_questions: list[str]
    attempted_sources: list[str]
    succeeded_sources: list[str]
    failed_sources: list[str]
    status: Literal["success", "partial", "failed"]
    notes: Any

    @model_validator(mode="after")
    def coverage(self):
        for key in (
            "targeted_questions",
            "completed_questions",
            "attempted_sources",
            "succeeded_sources",
            "failed_sources",
        ):
            values = getattr(self, key)
            if len(values) != len(set(values)) or any(
                not item.strip() for item in values
            ):
                raise ValueError("Coverage identifiers must be unique and nonempty")
        if any(
            not __import__("re").fullmatch(r"Q\d{2}", q)
            for q in self.targeted_questions + self.completed_questions
        ):
            raise ValueError("Question coverage must use QXX IDs")
        a, s, f = (
            set(getattr(self, k))
            for k in ("attempted_sources", "succeeded_sources", "failed_sources")
        )
        if (
            s & f
            or a != s | f
            or not set(self.completed_questions) <= set(self.targeted_questions)
        ):
            raise ValueError("Inconsistent monitoring coverage")
        if self.status == "success" and (
            not a
            or not self.targeted_questions
            or f
            or set(self.completed_questions) != set(self.targeted_questions)
        ):
            raise ValueError("Success needs complete coverage")
        if self.status == "failed" and (s or self.completed_questions):
            raise ValueError("Successful checks require partial status")
        if (
            self.completed_at < self.started_at
            or set(self.time_window) != {"start", "end"}
            or self.time_window["start"] > self.time_window["end"]
            or self.time_window["end"] > self.completed_at
        ):
            raise ValueError("Invalid monitoring chronology")
        return self
