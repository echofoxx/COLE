import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { useAuth } from "./store/auth";
import Login from "./modules/gateway/Login";
import Gateway from "./modules/gateway/Gateway";
import OemEditor from "./modules/oem-editor/OemEditor";
import Functional from "./modules/functional/Functional";
import VulnLibrary from "./modules/vuln/VulnLibrary";
import CapabilityLibrary from "./modules/capability/CapabilityLibrary";
import Planner from "./modules/planner/Planner";
import Results from "./modules/results/Results";
import Admin from "./modules/admin/Admin";

function Protected({ children }: { children: React.ReactNode }) {
  const session = useAuth((s) => s.session);
  if (!session) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Protected><Gateway /></Protected>} />
      <Route path="/oem" element={<Protected><OemEditor /></Protected>} />
      <Route path="/oem/:oemId" element={<Protected><OemEditor /></Protected>} />
      <Route path="/functional" element={<Protected><Functional /></Protected>} />
      <Route path="/vulnerabilities" element={<Protected><VulnLibrary /></Protected>} />
      <Route path="/capabilities" element={<Protected><CapabilityLibrary /></Protected>} />
      <Route path="/planner" element={<Protected><Planner /></Protected>} />
      <Route path="/results" element={<Protected><Results /></Protected>} />
      <Route path="/admin" element={<Protected><Admin /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
