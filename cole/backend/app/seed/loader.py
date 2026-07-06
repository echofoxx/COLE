"""Idempotent synthetic sample-pack loader.

Loads on first run. Everything here is SYNTHETIC / TRAINING DATA — NOT ACCREDITED.
No real vulnerabilities, exploits, targets, or capability performance data.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    AttackStep, Boundary, Capability, Group, Link, MissionFunction,
    MissionPlan, Node, OEM, User, Vulnerability,
)
from ..services.calculate import run_calculation
from ..services.security import hash_password

SEED_MARKER_GROUP = "Blue Cell"


def already_seeded(db: Session) -> bool:
    return db.scalar(select(User).where(User.username == "analyst")) is not None


def seed_all(db: Session) -> None:
    if already_seeded(db):
        return

    # ---- Groups & Users --------------------------------------------------
    blue = Group(name="Blue Cell", description="SYNTHETIC training group A")
    red = Group(name="Red Cell", description="SYNTHETIC training group B")
    db.add_all([blue, red])
    db.flush()

    admin = User(username="admin", display_name="Prototype Admin",
                 password_hash=hash_password("admin"),
                 permissions="view,edit,calculate,export,import,manage_groups")
    analyst = User(username="analyst", display_name="Blue Analyst",
                   password_hash=hash_password("analyst"),
                   permissions="view,edit,calculate,export,import")
    planner = User(username="planner", display_name="Red Planner",
                   password_hash=hash_password("planner"),
                   permissions="view,edit,calculate")
    admin.groups = [blue, red]
    analyst.groups = [blue]
    planner.groups = [red]
    db.add_all([admin, analyst, planner])
    db.flush()

    # ---- OEM A: SCADA power generation (owned by Blue Cell) ---------------
    scada = OEM(name="Riverbend Power Generation (SCADA)",
                description="SYNTHETIC power-generation control network. NOT ACCREDITED.",
                owner_group_id=blue.id, accreditation_status="demo", provenance="synthetic-seed")
    db.add(scada)
    db.flush()

    corp_b = Boundary(oem_id=scada.id, name="Corporate Enclave", boundary_type="enclave", x=40, y=40)
    ot_b = Boundary(oem_id=scada.id, name="OT / Process Zone", boundary_type="zone", x=40, y=320)
    db.add_all([corp_b, ot_b])
    db.flush()

    def node(**kw):
        kw.setdefault("provenance", "synthetic-seed")
        n = Node(oem_id=scada.id, **kw)
        db.add(n)
        return n

    ews = node(name="Engineering Workstation", node_type="server", role="Engineering",
               hardware="Dell OptiPlex", software=[{"name": "Windows", "version": "10"},
                                                    {"name": "PLC Studio", "version": "3.2"}],
               services=["rdp", "smb"], addresses=["10.10.1.10"], ports=[3389, 445],
               cpe_refs=["cpe:2.3:o:synthetic:windows:10"], mission_relevance=0.7,
               x=120, y=380, layers=["network", "persona", "osi-l3"], boundary_id=ot_b.id)
    hmi1 = node(name="Boiler HMI", node_type="hmi", role="Operator HMI",
                hardware="Industrial Panel PC",
                software=[{"name": "SCADA View", "version": "7.1"}],
                services=["http", "vnc"], addresses=["10.10.2.20"], ports=[80, 5900],
                cpe_refs=["cpe:2.3:a:synthetic:scadaview:7.1"], mission_relevance=0.85,
                x=360, y=380, layers=["network", "functional", "osi-l7"], boundary_id=ot_b.id)
    plc1 = node(name="Boiler PLC", node_type="plc", role="Boiler control",
                hardware="Synthetic PLC-9000",
                software=[{"name": "PLC Firmware", "version": "1.4"}],
                services=["modbus"], addresses=["10.10.2.30"], ports=[502],
                cpe_refs=["cpe:2.3:o:synthetic:plc9000_fw:1.4"], mission_relevance=0.95,
                x=600, y=380, layers=["network", "functional", "osi-l2"], boundary_id=ot_b.id)
    rtu1 = node(name="Turbine RTU", node_type="rtu", role="Turbine telemetry",
                hardware="Synthetic RTU-200", software=[{"name": "RTU OS", "version": "2.0"}],
                services=["dnp3"], addresses=["10.10.2.40"], ports=[20000],
                cpe_refs=["cpe:2.3:o:synthetic:rtu200:2.0"], mission_relevance=0.8,
                x=820, y=380, layers=["network", "functional"], boundary_id=ot_b.id)
    hist = node(name="Historian", node_type="database", role="Process historian",
                hardware="HP ProLiant",
                software=[{"name": "Historian DB", "version": "5.0"}],
                services=["sql", "http"], addresses=["10.10.1.50"], ports=[1433, 80],
                cpe_refs=["cpe:2.3:a:synthetic:historiandb:5.0"], mission_relevance=0.6,
                x=360, y=140, layers=["network", "osi-l7"], boundary_id=corp_b.id)
    fw = node(name="OT Firewall", node_type="firewall", role="IT/OT boundary",
              hardware="Synthetic FW-1000", software=[{"name": "FW OS", "version": "4.2"}],
              services=["https"], addresses=["10.10.1.1"], ports=[443],
              cpe_refs=["cpe:2.3:o:synthetic:fwos:4.2"], mission_relevance=0.5,
              x=120, y=140, layers=["network", "osi-l3"], boundary_id=corp_b.id)
    corpsrv = node(name="Corporate Server", node_type="server", role="Business IT",
                   hardware="Dell PowerEdge", software=[{"name": "Windows", "version": "2019"}],
                   services=["smb", "http"], addresses=["10.10.1.60"], ports=[445, 80],
                   cpe_refs=["cpe:2.3:o:synthetic:windows:2019"], mission_relevance=0.3,
                   x=600, y=140, layers=["network"], boundary_id=corp_b.id)
    router1 = node(name="Core Router", node_type="router", role="Core routing",
                   hardware="Synthetic RTR-500", software=[{"name": "Router OS", "version": "12.1"}],
                   services=["ssh", "snmp"], addresses=["10.10.0.1"], ports=[22, 161],
                   cpe_refs=["cpe:2.3:o:synthetic:routeros:12.1"], mission_relevance=0.4,
                   x=820, y=140, layers=["network", "osi-l3"], boundary_id=corp_b.id)
    sensor1 = node(name="Flue Gas Sensor", node_type="sensor", role="Emissions sensor",
                   hardware="Synthetic Sensor-X", software=[{"name": "Sensor FW", "version": "1.0"}],
                   services=["modbus"], addresses=["10.10.2.50"], ports=[502],
                   cpe_refs=["cpe:2.3:o:synthetic:sensorx_fw:1.0"], mission_relevance=0.55,
                   x=1040, y=380, layers=["network", "functional"], boundary_id=ot_b.id)
    db.flush()

    scada_nodes = [fw, hist, corpsrv, router1, ews, hmi1, plc1, rtu1, sensor1]

    def link(a, b, rel="network_path", directed=True):
        db.add(Link(oem_id=scada.id, source_id=a.id, target_id=b.id, relationship_type=rel, directed=directed))

    link(router1, fw)
    link(fw, ews)
    link(ews, hmi1)
    link(hmi1, plc1, rel="data_flow")
    link(plc1, rtu1, rel="dependency")
    link(plc1, sensor1, rel="data_flow")
    link(hmi1, hist, rel="data_flow")
    link(fw, corpsrv)
    link(fw, hist)

    # ---- Functional model: Generate Electricity --------------------------
    gen = MissionFunction(oem_id=scada.id, name="Generate Electricity",
                          description="Top-level mission function", weight=1.0)
    db.add(gen)
    db.flush()
    boiler = MissionFunction(oem_id=scada.id, parent_id=gen.id, name="Boiler Process", weight=0.6,
                             node_weights=[{"node_id": plc1.id, "weight": 0.6},
                                           {"node_id": hmi1.id, "weight": 0.25},
                                           {"node_id": sensor1.id, "weight": 0.15}])
    turbine = MissionFunction(oem_id=scada.id, parent_id=gen.id, name="Turbine Control", weight=0.4,
                              node_weights=[{"node_id": rtu1.id, "weight": 0.7},
                                            {"node_id": ews.id, "weight": 0.3}])
    db.add_all([boiler, turbine])
    db.flush()

    # ---- OEM B: UARS / UAV mission control (owned by Red Cell) ------------
    uav = OEM(name="Falcon UARS Mission Control",
              description="SYNTHETIC UAV/UARS ground-control network. NOT ACCREDITED.",
              owner_group_id=red.id, accreditation_status="demo", provenance="synthetic-seed")
    db.add(uav)
    db.flush()

    def unode(**kw):
        kw.setdefault("provenance", "synthetic-seed")
        n = Node(oem_id=uav.id, **kw)
        db.add(n)
        return n

    gcs = unode(name="Ground Control Station", node_type="uav_control", role="Flight control",
                hardware="Synthetic GCS-10", software=[{"name": "GCS Software", "version": "9.0"}],
                services=["http", "datalink"], addresses=["192.168.5.10"], ports=[80],
                cpe_refs=["cpe:2.3:a:synthetic:gcs:9.0"], mission_relevance=0.95, x=160, y=200)
    dlink = unode(name="Datalink Terminal", node_type="radio", role="C2 datalink",
                  hardware="Synthetic Radio-77", software=[{"name": "Radio FW", "version": "3.3"}],
                  services=["datalink"], addresses=["192.168.5.20"], ports=[], mission_relevance=0.8,
                  cpe_refs=["cpe:2.3:o:synthetic:radiofw:3.3"], x=440, y=200)
    payload = unode(name="Sensor Payload Controller", node_type="sensor", role="ISR payload",
                    hardware="Synthetic EO/IR", software=[{"name": "Payload OS", "version": "2.1"}],
                    services=["rtsp"], addresses=["192.168.5.30"], ports=[554], mission_relevance=0.7,
                    cpe_refs=["cpe:2.3:o:synthetic:payloados:2.1"], x=720, y=200)
    c2 = unode(name="C2 Server", node_type="server", role="Mission C2",
               hardware="Synthetic Rugged Server", software=[{"name": "Linux", "version": "8"}],
               services=["ssh", "http"], addresses=["192.168.5.40"], ports=[22, 80], mission_relevance=0.85,
               cpe_refs=["cpe:2.3:o:synthetic:linux:8"], x=440, y=380)
    db.flush()
    link_u = lambda a, b, rel="network_path": db.add(  # noqa: E731
        Link(oem_id=uav.id, source_id=a.id, target_id=b.id, relationship_type=rel))
    link_u(c2, gcs)
    link_u(gcs, dlink, "data_flow")
    link_u(dlink, payload, "data_flow")

    uav_fly = MissionFunction(oem_id=uav.id, name="Conduct ISR Mission", weight=1.0)
    db.add(uav_fly)
    db.flush()
    db.add(MissionFunction(oem_id=uav.id, parent_id=uav_fly.id, name="Maintain Datalink", weight=0.5,
                           node_weights=[{"node_id": dlink.id, "weight": 0.7},
                                         {"node_id": gcs.id, "weight": 0.3}]))
    db.add(MissionFunction(oem_id=uav.id, parent_id=uav_fly.id, name="Collect ISR", weight=0.5,
                           node_weights=[{"node_id": payload.id, "weight": 1.0}]))

    # ---- Vulnerabilities (synthetic) -------------------------------------
    from .sample_data import VULNS, CAPABILITIES
    for v in VULNS:
        db.add(Vulnerability(provenance="synthetic-seed", **v))

    # ---- Capabilities (synthetic metadata) -------------------------------
    caps: dict[str, Capability] = {}
    for c in CAPABILITIES:
        cap = Capability(provenance="synthetic-seed", **c)
        db.add(cap)
        db.flush()
        caps[cap.name] = cap

    db.commit()

    # ---- Sample chained mission plan + calculation run -------------------
    plan = MissionPlan(oem_id=scada.id, name="Boiler Disruption COA (chained)",
                       description="SYNTHETIC 3-step exchange chain. NOT ACCREDITED.",
                       sequencing_type="chained", effects_model="baseline_v1",
                       provenance="synthetic-seed")
    db.add(plan)
    db.flush()
    db.add_all([
        AttackStep(plan_id=plan.id, sequence_index=0, source_node_id=router1.id,
                   target_node_id=ews.id, capability_id=caps["Remote Service Access Kit"].id),
        AttackStep(plan_id=plan.id, sequence_index=1, source_node_id=ews.id,
                   target_node_id=hmi1.id, capability_id=caps["HMI Interface Manipulation"].id),
        AttackStep(plan_id=plan.id, sequence_index=2, source_node_id=hmi1.id,
                   target_node_id=plc1.id, capability_id=caps["ICS Controller Logic Effect"].id),
    ])
    db.commit()
    db.refresh(plan)

    run_calculation(db, plan, admin)
    db.commit()
