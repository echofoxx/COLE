from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Boundary, Link, Node, OEM, User
from ..schemas import (
    BoundaryIn, BoundaryOut, LinkIn, LinkOut, NodeIn, NodeOut,
    OEMDetail, OEMIn, OEMOut,
)
from ..services import audit, security
from .deps import current_user

router = APIRouter(prefix="/api/oems", tags=["oem"])


def _load_oem(db: Session, user: User, oem_id: int) -> OEM:
    oem = db.get(OEM, oem_id)
    if not oem:
        raise HTTPException(404, "OEM not found")
    if not security.can_access_oem(db, user, oem):
        raise HTTPException(403, "Not authorized for this OEM (RBAC)")
    return oem


@router.get("", response_model=list[OEMOut])
def list_oems(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = security.visible_oem_ids(db, user)
    return list(db.scalars(select(OEM).where(OEM.id.in_(ids))))


@router.post("", response_model=OEMOut)
def create_oem(body: OEMIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "edit"):
        raise HTTPException(403, "Missing permission: edit")
    gid = body.owner_group_id or (user.groups[0].id if user.groups else None)
    oem = OEM(name=body.name, description=body.description, owner_group_id=gid,
              accreditation_status=body.accreditation_status, provenance="user-created")
    db.add(oem)
    db.commit()
    db.refresh(oem)
    audit.record(db, action="edit", user=user, entity_type="oem", entity_id=oem.id, detail=f"create OEM {oem.name}")
    return oem


@router.get("/{oem_id}", response_model=OEMDetail)
def get_oem(oem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _load_oem(db, user, oem_id)


@router.post("/{oem_id}/duplicate", response_model=OEMOut)
def duplicate_oem(oem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    src = _load_oem(db, user, oem_id)
    copy = OEM(name=f"{src.name} (copy)", description=src.description,
               owner_group_id=src.owner_group_id, accreditation_status=src.accreditation_status,
               provenance="duplicated")
    db.add(copy)
    db.flush()
    id_map: dict[int, int] = {}
    for n in src.nodes:
        nn = Node(oem_id=copy.id, name=n.name, node_type=n.node_type, role=n.role,
                  hardware=n.hardware, software=n.software, services=n.services,
                  addresses=n.addresses, ports=n.ports, cpe_refs=n.cpe_refs,
                  mission_relevance=n.mission_relevance, owner_operator=n.owner_operator,
                  x=n.x, y=n.y, layers=n.layers, provenance="duplicated")
        db.add(nn)
        db.flush()
        id_map[n.id] = nn.id
    for l in src.links:
        db.add(Link(oem_id=copy.id, source_id=id_map.get(l.source_id, l.source_id),
                    target_id=id_map.get(l.target_id, l.target_id), directed=l.directed,
                    relationship_type=l.relationship_type, label=l.label))
    db.commit()
    db.refresh(copy)
    audit.record(db, action="edit", user=user, entity_type="oem", entity_id=copy.id, detail=f"duplicate of {src.id}")
    return copy


@router.patch("/{oem_id}/group", response_model=OEMOut)
def move_oem_group(oem_id: int, group_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "manage_groups"):
        raise HTTPException(403, "Missing permission: manage_groups")
    oem = db.get(OEM, oem_id)
    if not oem:
        raise HTTPException(404, "OEM not found")
    old = oem.owner_group_id
    oem.owner_group_id = group_id
    oem.version += 1
    db.commit()
    db.refresh(oem)
    audit.record(db, action="move_oem", user=user, entity_type="oem", entity_id=oem.id,
                 detail=f"group {old} -> {group_id}")
    return oem


@router.delete("/{oem_id}")
def delete_oem(oem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    oem = _load_oem(db, user, oem_id)
    if not security.has_permission(user, "edit"):
        raise HTTPException(403, "Missing permission: edit")
    db.delete(oem)
    db.commit()
    audit.record(db, action="edit", user=user, entity_type="oem", entity_id=oem_id, detail="delete OEM")
    return {"ok": True}


# ---- nodes ----
@router.post("/{oem_id}/nodes", response_model=NodeOut)
def add_node(oem_id: int, body: NodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    node = Node(oem_id=oem_id, provenance="user-created", **body.model_dump())
    db.add(node)
    oem = db.get(OEM, oem_id)
    oem.version += 1
    db.commit()
    db.refresh(node)
    audit.record(db, action="edit", user=user, entity_type="node", entity_id=node.id, detail=f"add node {node.name}")
    return node


@router.put("/{oem_id}/nodes/{node_id}", response_model=NodeOut)
def update_node(oem_id: int, node_id: int, body: NodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    node = db.get(Node, node_id)
    if not node or node.oem_id != oem_id:
        raise HTTPException(404, "Node not found")
    for k, v in body.model_dump().items():
        setattr(node, k, v)
    db.commit()
    db.refresh(node)
    audit.record(db, action="edit", user=user, entity_type="node", entity_id=node.id, detail=f"edit node {node.name}")
    return node


@router.delete("/{oem_id}/nodes/{node_id}")
def delete_node(oem_id: int, node_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    node = db.get(Node, node_id)
    if not node or node.oem_id != oem_id:
        raise HTTPException(404, "Node not found")
    db.delete(node)
    db.commit()
    audit.record(db, action="edit", user=user, entity_type="node", entity_id=node_id, detail="delete node")
    return {"ok": True}


# ---- links ----
@router.post("/{oem_id}/links", response_model=LinkOut)
def add_link(oem_id: int, body: LinkIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    link = Link(oem_id=oem_id, **body.model_dump())
    db.add(link)
    db.commit()
    db.refresh(link)
    audit.record(db, action="edit", user=user, entity_type="link", entity_id=link.id, detail="add link")
    return link


@router.delete("/{oem_id}/links/{link_id}")
def delete_link(oem_id: int, link_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    link = db.get(Link, link_id)
    if not link or link.oem_id != oem_id:
        raise HTTPException(404, "Link not found")
    db.delete(link)
    db.commit()
    return {"ok": True}


# ---- boundaries ----
@router.post("/{oem_id}/boundaries", response_model=BoundaryOut)
def add_boundary(oem_id: int, body: BoundaryIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _load_oem(db, user, oem_id)
    b = Boundary(oem_id=oem_id, **body.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return b
