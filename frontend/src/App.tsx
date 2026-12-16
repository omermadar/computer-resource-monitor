import { Activity, History, Monitor } from "lucide-react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { useLiveMetrics } from "./api/useLiveMetrics";
import { ComputerDetailPage } from "./pages/ComputerDetailPage";
import { EventHistoryPage } from "./pages/EventHistoryPage";
import { OverviewPage } from "./pages/OverviewPage";

/** Root dashboard shell with top navigation, WebSocket stream badge, and client routes. */
export function App() {
  const { computers, history, wsConnected, loading, refresh } = useLiveMetrics();

  return (
    <BrowserRouter>
      <div className="app-shell">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
            <NavLink to="/" className="brand">
              <Activity size={18} color="#3b82f6" />
              <span>Resource Monitor</span>
            </NavLink>
            <nav className="nav-links">
              <NavLink
                to="/"
                end
                className={({ isActive }) =>
                  `nav-link ${isActive ? "active" : ""}`
                }
              >
                <Monitor size={14} /> Overview
              </NavLink>
              <NavLink
                to="/events"
                className={({ isActive }) =>
                  `nav-link ${isActive ? "active" : ""}`
                }
              >
                <History size={14} /> Event History
              </NavLink>
            </nav>
          </div>

          <span className={`badge ${wsConnected ? "badge-ok" : "badge-warn"}`}>
            {wsConnected ? "Live Stream" : "Reconnecting..."}
          </span>
        </header>

        <main className="main-content">
          <Routes>
            <Route
              path="/"
              element={
                <OverviewPage
                  computers={computers}
                  loading={loading}
                  onRefresh={refresh}
                />
              }
            />
            <Route
              path="/computers/:id"
              element={
                <ComputerDetailPage
                  computers={computers}
                  history={history}
                  onRefresh={refresh}
                />
              }
            />
            <Route
              path="/events"
              element={<EventHistoryPage computers={computers} />}
            />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
