export interface SessionInfo {
  token: string;
  username: string;
  display_name: string;
  permissions: string[];
  groups: string[];
  session_name: string;
}

export interface NodeT {
  id: number;
  oem_id: number;
  name: string;
  node_type: string;
  role: string;
  hardware: string;
  software: { name: string; version?: string }[];
  services: string[];
  addresses: string[];
  ports: number[];
  cpe_refs: string[];
  mission_relevance: number;
  owner_operator: string;
  x: number;
  y: number;
  layers: string[];
  boundary_id?: number | null;
}

export interface LinkT {
  id: number;
  oem_id: number;
  source_id: number;
  target_id: number;
  directed: boolean;
  relationship_type: string;
  label: string;
}

export interface BoundaryT {
  id: number;
  oem_id: number;
  name: string;
  boundary_type: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface OEM {
  id: number;
  name: string;
  description: string;
  owner_group_id?: number | null;
  version: number;
  accreditation_status: string;
  provenance: string;
}

export interface OEMDetail extends OEM {
  nodes: NodeT[];
  links: LinkT[];
  boundaries: BoundaryT[];
}

export interface MissionFunction {
  id: number;
  oem_id: number;
  parent_id?: number | null;
  name: string;
  description: string;
  weight: number;
  node_weights: { node_id: number; weight: number }[];
}

export interface Vulnerability {
  id: number;
  synthetic_id: string;
  title: string;
  description: string;
  affected_cpe: string;
  affected_software: string;
  affected_version: string;
  affected_service: string;
  severity: number;
  exploitability: number;
  source: string;
  provenance: string;
}

export interface Capability {
  id: number;
  name: string;
  description: string;
  effect_type: string;
  technique_tags: string[];
  target_config_requirements: Record<string, unknown>;
  prerequisites: string[];
  expected_effect: string;
  reliability: number;
  accreditation_status: string;
  provenance: string;
}

export interface AttackStep {
  id?: number;
  sequence_index: number;
  source_node_id?: number | null;
  target_node_id: number;
  capability_id: number;
}

export interface MissionPlan {
  id: number;
  oem_id: number;
  name: string;
  description: string;
  sequencing_type: string;
  effects_model: string;
  calc_settings: Record<string, unknown>;
  version: number;
  steps: AttackStep[];
}

export interface CalculationRun {
  id: number;
  plan_id: number;
  oem_id: number;
  model_version: string;
  assumptions: string;
  input_snapshot: Record<string, any>;
  outputs: Record<string, any>;
  user_id?: number | null;
}
