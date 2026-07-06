"""Pydantic v2 schemas for COLE API."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth ----
class LoginRequest(BaseModel):
    username: str
    password: str
    session_name: str = ""


class SessionInfo(BaseModel):
    token: str
    username: str
    display_name: str
    permissions: list[str]
    groups: list[str]
    session_name: str


# ---- nodes / links / boundaries ----
class NodeIn(BaseModel):
    name: str
    node_type: str
    role: str = ""
    hardware: str = ""
    software: list[dict] = []
    services: list[str] = []
    addresses: list[str] = []
    ports: list[int] = []
    cpe_refs: list[str] = []
    mission_relevance: float = 0.5
    owner_operator: str = ""
    x: float = 0.0
    y: float = 0.0
    layers: list[str] = []
    boundary_id: Optional[int] = None


class NodeOut(NodeIn, ORMModel):
    id: int
    oem_id: int
    provenance: str = ""


class LinkIn(BaseModel):
    source_id: int
    target_id: int
    directed: bool = True
    relationship_type: str = "network_path"
    label: str = ""


class LinkOut(LinkIn, ORMModel):
    id: int
    oem_id: int


class BoundaryIn(BaseModel):
    name: str
    boundary_type: str = "zone"
    x: float = 0.0
    y: float = 0.0
    width: float = 320.0
    height: float = 220.0


class BoundaryOut(BoundaryIn, ORMModel):
    id: int
    oem_id: int


# ---- OEM ----
class OEMIn(BaseModel):
    name: str
    description: str = ""
    owner_group_id: Optional[int] = None
    accreditation_status: str = "demo"


class OEMOut(ORMModel):
    id: int
    name: str
    description: str
    owner_group_id: Optional[int]
    version: int
    accreditation_status: str
    provenance: str


class OEMDetail(OEMOut):
    nodes: list[NodeOut] = []
    links: list[LinkOut] = []
    boundaries: list[BoundaryOut] = []


# ---- functional ----
class MissionFunctionIn(BaseModel):
    parent_id: Optional[int] = None
    name: str
    description: str = ""
    weight: float = 1.0
    node_weights: list[dict] = []


class MissionFunctionOut(MissionFunctionIn, ORMModel):
    id: int
    oem_id: int


# ---- vuln ----
class VulnerabilityIn(BaseModel):
    synthetic_id: str
    title: str
    description: str = ""
    affected_cpe: str = ""
    affected_software: str = ""
    affected_version: str = ""
    affected_service: str = ""
    severity: float = 5.0
    exploitability: float = 0.5
    source: str = "manual"


class VulnerabilityOut(VulnerabilityIn, ORMModel):
    id: int
    provenance: str = ""


# ---- capability ----
class CapabilityIn(BaseModel):
    name: str
    description: str = ""
    effect_type: str = "access"
    technique_tags: list[str] = []
    target_config_requirements: dict = {}
    prerequisites: list[str] = []
    expected_effect: str = ""
    reliability: float = 0.7
    accreditation_status: str = "demo"


class CapabilityOut(CapabilityIn, ORMModel):
    id: int
    provenance: str = ""


# ---- planning ----
class AttackStepIn(BaseModel):
    sequence_index: int = 0
    source_node_id: Optional[int] = None
    target_node_id: int
    capability_id: int


class AttackStepOut(AttackStepIn, ORMModel):
    id: int
    plan_id: int


class MissionPlanIn(BaseModel):
    oem_id: int
    name: str
    description: str = ""
    sequencing_type: str = "single"
    effects_model: str = "baseline_v1"
    calc_settings: dict = {}
    steps: list[AttackStepIn] = []


class MissionPlanOut(ORMModel):
    id: int
    oem_id: int
    name: str
    description: str
    sequencing_type: str
    effects_model: str
    calc_settings: dict
    version: int
    steps: list[AttackStepOut] = []


# ---- results ----
class CalculationRunOut(ORMModel):
    id: int
    plan_id: int
    oem_id: int
    model_version: str
    assumptions: str
    input_snapshot: dict
    outputs: dict
    user_id: Optional[int]


# ---- admin ----
class GroupIn(BaseModel):
    name: str
    description: str = ""


class GroupOut(ORMModel):
    id: int
    name: str
    description: str


class UserOut(ORMModel):
    id: int
    username: str
    display_name: str
    permissions: str


class AuditEventOut(ORMModel):
    id: int
    user_id: Optional[int]
    username: str
    action: str
    entity_type: str
    entity_id: Optional[int]
    detail: str
