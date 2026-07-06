"""SQLAlchemy entities for COLE.

Every domain record carries provenance + version fields. Capabilities and
vulnerabilities are *catalog metadata only* — they never hold executable
exploit content. All seeded data is SYNTHETIC / TRAINING DATA — NOT ACCREDITED.
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Column,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------
group_members = Table(
    "group_members",
    Base.metadata,
    Column("group_id", ForeignKey("groups.id"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True),
)


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    members: Mapped[list["User"]] = relationship(secondary=group_members, back_populates="groups")
    oems: Mapped[list["OEM"]] = relationship(back_populates="group")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    # Coarse permissions as a comma set: view,edit,manage_groups,calculate,export,import
    permissions: Mapped[str] = mapped_column(String(255), default="view")
    groups: Mapped[list[Group]] = relationship(secondary=group_members, back_populates="members")


class Session(Base):
    __tablename__ = "sessions"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------------------
# OEM (Operational Environment Model) + graph
# ---------------------------------------------------------------------------
class OEM(Base):
    __tablename__ = "oems"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_group_id: Mapped[Optional[int]] = mapped_column(ForeignKey("groups.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    accreditation_status: Mapped[str] = mapped_column(String(40), default="demo")
    provenance: Mapped[str] = mapped_column(String(255), default="synthetic-seed")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    group: Mapped[Optional[Group]] = relationship(back_populates="oems")
    nodes: Mapped[list["Node"]] = relationship(back_populates="oem", cascade="all, delete-orphan")
    links: Mapped[list["Link"]] = relationship(back_populates="oem", cascade="all, delete-orphan")
    boundaries: Mapped[list["Boundary"]] = relationship(back_populates="oem", cascade="all, delete-orphan")
    functions: Mapped[list["MissionFunction"]] = relationship(back_populates="oem", cascade="all, delete-orphan")
    plans: Mapped[list["MissionPlan"]] = relationship(back_populates="oem", cascade="all, delete-orphan")


class Node(Base):
    __tablename__ = "nodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    name: Mapped[str] = mapped_column(String(160))
    node_type: Mapped[str] = mapped_column(String(60))  # server, plc, hmi, rtu, router, firewall, sensor, uav_control...
    role: Mapped[str] = mapped_column(String(120), default="")
    hardware: Mapped[str] = mapped_column(String(160), default="")
    software: Mapped[list] = mapped_column(JSON, default=list)      # [{name, version}]
    services: Mapped[list] = mapped_column(JSON, default=list)      # ["modbus", "http"]
    addresses: Mapped[list] = mapped_column(JSON, default=list)     # ["10.0.0.5"]
    ports: Mapped[list] = mapped_column(JSON, default=list)         # [502, 80]
    cpe_refs: Mapped[list] = mapped_column(JSON, default=list)      # ["cpe:2.3:..."]
    mission_relevance: Mapped[float] = mapped_column(Float, default=0.5)
    owner_operator: Mapped[str] = mapped_column(String(120), default="")
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    layers: Mapped[list] = mapped_column(JSON, default=list)        # ["network","persona","osi-l3"]
    boundary_id: Mapped[Optional[int]] = mapped_column(ForeignKey("boundaries.id"))
    provenance: Mapped[str] = mapped_column(String(255), default="synthetic-seed")

    oem: Mapped[OEM] = relationship(back_populates="nodes")


class Link(Base):
    __tablename__ = "links"
    id: Mapped[int] = mapped_column(primary_key=True)
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    source_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    target_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    directed: Mapped[bool] = mapped_column(Boolean, default=True)
    relationship_type: Mapped[str] = mapped_column(String(40), default="network_path")  # network_path|data_flow|dependency|attack_path
    label: Mapped[str] = mapped_column(String(120), default="")

    oem: Mapped[OEM] = relationship(back_populates="links")


class Boundary(Base):
    __tablename__ = "boundaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    name: Mapped[str] = mapped_column(String(160))
    boundary_type: Mapped[str] = mapped_column(String(40), default="zone")  # zone|segment|enclave|vlan|mission|functional
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    width: Mapped[float] = mapped_column(Float, default=320.0)
    height: Mapped[float] = mapped_column(Float, default=220.0)

    oem: Mapped[OEM] = relationship(back_populates="boundaries")


# ---------------------------------------------------------------------------
# Functional model
# ---------------------------------------------------------------------------
class MissionFunction(Base):
    __tablename__ = "mission_functions"
    id: Mapped[int] = mapped_column(primary_key=True)
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    parent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("mission_functions.id"))
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    # supporting nodes: [{node_id, weight}]
    node_weights: Mapped[list] = mapped_column(JSON, default=list)

    oem: Mapped[OEM] = relationship(back_populates="functions")
    children: Mapped[list["MissionFunction"]] = relationship()


# ---------------------------------------------------------------------------
# Vulnerability & Capability catalogs (metadata only)
# ---------------------------------------------------------------------------
class Vulnerability(Base):
    __tablename__ = "vulnerabilities"
    id: Mapped[int] = mapped_column(primary_key=True)
    synthetic_id: Mapped[str] = mapped_column(String(40), unique=True)  # e.g. SYN-CVE-2025-0001
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    affected_cpe: Mapped[str] = mapped_column(String(255), default="")
    affected_software: Mapped[str] = mapped_column(String(160), default="")
    affected_version: Mapped[str] = mapped_column(String(80), default="")
    affected_service: Mapped[str] = mapped_column(String(80), default="")
    severity: Mapped[float] = mapped_column(Float, default=5.0)       # CVSS-style 0-10
    exploitability: Mapped[float] = mapped_column(Float, default=0.5)  # 0-1
    source: Mapped[str] = mapped_column(String(40), default="manual")  # nvd_import|manual
    provenance: Mapped[str] = mapped_column(String(255), default="synthetic-seed")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Capability(Base):
    __tablename__ = "capabilities"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    effect_type: Mapped[str] = mapped_column(String(60), default="access")  # access|manipulate|deny|degrade|destroy|collect
    technique_tags: Mapped[list] = mapped_column(JSON, default=list)  # ATT&CK-style tags only, no exploit content
    # target_config_requirements: structured metadata the abstract model matches against
    target_config_requirements: Mapped[dict] = mapped_column(JSON, default=dict)
    prerequisites: Mapped[list] = mapped_column(JSON, default=list)
    expected_effect: Mapped[str] = mapped_column(Text, default="")
    reliability: Mapped[float] = mapped_column(Float, default=0.7)  # 0-1
    provenance: Mapped[str] = mapped_column(String(255), default="synthetic-seed")
    accreditation_status: Mapped[str] = mapped_column(String(40), default="demo")
    # accredited|non_accredited|experimental|demo|deprecated
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Mission planning
# ---------------------------------------------------------------------------
class MissionPlan(Base):
    __tablename__ = "mission_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    sequencing_type: Mapped[str] = mapped_column(String(40), default="single")  # single|chained
    effects_model: Mapped[str] = mapped_column(String(60), default="baseline_v1")
    calc_settings: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    provenance: Mapped[str] = mapped_column(String(255), default="synthetic-seed")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    oem: Mapped[OEM] = relationship(back_populates="plans")
    steps: Mapped[list["AttackStep"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="AttackStep.sequence_index"
    )


class AttackStep(Base):
    __tablename__ = "attack_steps"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("mission_plans.id"))
    sequence_index: Mapped[int] = mapped_column(Integer, default=0)
    source_node_id: Mapped[Optional[int]] = mapped_column(ForeignKey("nodes.id"))
    target_node_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    capability_id: Mapped[int] = mapped_column(ForeignKey("capabilities.id"))

    plan: Mapped[MissionPlan] = relationship(back_populates="steps")


# ---------------------------------------------------------------------------
# Calculation history + results (immutable snapshots)
# ---------------------------------------------------------------------------
class CalculationRun(Base):
    __tablename__ = "calculation_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("mission_plans.id"))
    oem_id: Mapped[int] = mapped_column(ForeignKey("oems.id"))
    model_version: Mapped[str] = mapped_column(String(40))
    assumptions: Mapped[str] = mapped_column(Text, default="")
    input_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    outputs: Mapped[dict] = mapped_column(JSON, default=dict)  # full traceable result tree
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    username: Mapped[str] = mapped_column(String(80), default="")
    action: Mapped[str] = mapped_column(String(60))  # edit|import|calculate|export|login|move_oem...
    entity_type: Mapped[str] = mapped_column(String(60), default="")
    entity_id: Mapped[Optional[int]] = mapped_column(Integer)
    detail: Mapped[str] = mapped_column(Text, default="")
