import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import { Spinner } from "./components/ui";
import Benchmarks from "./pages/Benchmarks";
import Explorer from "./pages/Explorer";
import Ingestion from "./pages/Ingestion";
import { Login, Signup } from "./pages/AuthPages";
import Metadata from "./pages/Metadata";
import Monitoring from "./pages/Monitoring";
import Overview from "./pages/Overview";
import PipelineStudio from "./pages/PipelineStudio";
import Search from "./pages/Search";
import Settings from "./pages/Settings";
import Users from "./pages/Users";

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <div className="grid min-h-screen place-items-center"><Spinner /></div>;
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="pipeline" element={<PipelineStudio />} />
        <Route path="ingestion" element={<Ingestion />} />
        <Route path="explorer" element={<Explorer />} />
        <Route path="search" element={<Search />} />
        <Route path="metadata" element={<Metadata />} />
        <Route path="benchmarks" element={<Benchmarks />} />
        <Route path="monitoring" element={<Monitoring />} />
        {user.tier >= 4 && <Route path="users" element={<Users />} />}
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
