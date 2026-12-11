import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import { Loading } from "./components/ui.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import Chat from "./pages/Chat.jsx";
import Compare from "./pages/Compare.jsx";
import Library from "./pages/Library.jsx";
import Login from "./pages/Login.jsx";
import PaperDetail from "./pages/PaperDetail.jsx";
import Reports from "./pages/Reports.jsx";

// The chart library is large, so pages that draw charts load only when opened.
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const Gaps = lazy(() => import("./pages/Gaps.jsx"));

export default function App() {
  const { user, checking } = useAuth();
  if (checking) return <Loading label="Opening your library" />;
  if (!user) return <Login />;

  return (
    <Layout>
      <Suspense fallback={<Loading />}>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/library" element={<Library />} />
          <Route path="/papers/:paperId" element={<PaperDetail />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/gaps" element={<Gaps />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/reports/:reportId" element={<Reports />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </Layout>
  );
}
