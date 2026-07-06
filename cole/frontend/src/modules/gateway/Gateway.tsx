import { Link } from "react-router-dom";

const TILES = [
  ["/oem", "Network Characterization", "Build & edit OEM graphs — IT and OT/ICS nodes, links, boundaries, layers.", "🖧"],
  ["/functional", "Functional Characterization", "Decompose mission functions and map them to supporting nodes.", "🧩"],
  ["/planner", "Mission Planning", "Compose attack COAs against an OEM and calculate mission impact.", "🎯"],
  ["/capabilities", "Capability Management", "Catalog of synthetic capabilities with accreditation status.", "🧰"],
  ["/admin", "Group Management", "RBAC groups, users, OEM ownership, and the audit log.", "👥"],
  ["/vulnerabilities", "Vulnerability Management", "Synthetic vuln library + offline NVD-style importer.", "🛡"],
];

export default function Gateway() {
  return (
    <div className="max-w-5xl mx-auto">
      <div className="mb-4">
        <h1 className="text-xl font-bold">COLE Gateway</h1>
        <p className="text-sm text-slate-400">
          Commander decision-support for cyberspace operations planning. All data is synthetic and unaccredited.
        </p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {TILES.map(([path, title, desc, icon]) => (
          <Link key={path} to={path} className="panel p-4 hover:border-cole-accent transition-colors">
            <div className="text-3xl mb-2">{icon}</div>
            <div className="font-semibold text-slate-100">{title}</div>
            <div className="text-xs text-slate-400 mt-1">{desc}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
