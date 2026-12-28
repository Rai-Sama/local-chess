import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import Navbar from "./components/Navbar";
import AiCoachDrawer from "./components/AiCoachDrawer";
import AnalyzePage from "./pages/AnalyzePage";
import PlayersImportPage from "./pages/PlayersImportPage";
import InsightsPage from "./pages/InsightsPage";
import OpeningExplorerPage from "./pages/OpeningExplorerPage";
import SettingsPage from "./pages/SettingsPage";

export default function App() {
  const [activeTab, setActiveTab] = useState("analyze");
  const [navTarget, setNavTarget] = useState(null);
  const [settings, setSettings] = useState({ fleet: [], selected_model: "auto" });
  const [selectedModel, setSelectedModel] = useState("auto");
  const [lastModelMeta, setLastModelMeta] = useState(null);
  const [queueStatus, setQueueStatus] = useState(null);

  const [coachOpen, setCoachOpen] = useState(false);
  const [coachConfig, setCoachConfig] = useState(null);

  const refreshQueue = useCallback(() => {
    api.queueStatus().then(setQueueStatus).catch(() => {});
  }, []);

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setSelectedModel(s.selected_model || "auto");
    }).catch(() => {});
    refreshQueue();
  }, [refreshQueue]);

  useEffect(() => {
    const interval = setInterval(() => {
      refreshQueue();
    }, queueStatus?.running ? 2500 : 12000);
    return () => clearInterval(interval);
  }, [queueStatus?.running, refreshQueue]);

  function handleSelectModel(val) {
    setSelectedModel(val);
    api.saveSettings({ selected_model: val }).catch(() => {});
  }

  function handleOpenGame(gameId, ply = 0, color = null) {
    setNavTarget({ type: "game", gameId, ply, color, ts: Date.now() });
    setActiveTab("analyze");
  }

  function handleOpenStudyLine({ title, eco, forSide, moves }) {
    setNavTarget({ type: "study", title, eco, forSide, moves, ts: Date.now() });
    setActiveTab("analyze");
  }

  const canOpenCoach = ["analyze", "insights", "openings"].includes(activeTab) && Boolean(coachConfig);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        fleet={settings.fleet}
        selectedModel={selectedModel}
        onSelectModel={handleSelectModel}
        lastModelMeta={lastModelMeta}
        queueStatus={queueStatus}
        onQueuePause={() => api.queuePause().then(setQueueStatus)}
        onQueueResume={() => api.queueResume().then(setQueueStatus)}
        onQueueStop={() => api.queueStop().then(setQueueStatus)}
        onOpenCoach={() => setCoachOpen(true)}
        canOpenCoach={canOpenCoach}
      />

      <main>
        {activeTab === "analyze" && (
          <AnalyzePage
            navTarget={navTarget}
            onClearStudyLine={() => setNavTarget(null)}
            onRegisterCoach={setCoachConfig}
            onOpenCoach={() => setCoachOpen(true)}
          />
        )}
        {activeTab === "players" && (
          <PlayersImportPage
            onOpenGame={(gid) => handleOpenGame(gid, 0, null)}
            queueStatus={queueStatus}
            onRefreshQueue={refreshQueue}
          />
        )}
        {activeTab === "insights" && (
          <InsightsPage
            queueStatus={queueStatus}
            onRefreshQueue={refreshQueue}
            onOpenGameAtPly={(gid, ply, color) => handleOpenGame(gid, ply, color)}
            onOpenStudyLine={handleOpenStudyLine}
            onRegisterCoach={setCoachConfig}
            onOpenCoach={() => setCoachOpen(true)}
          />
        )}
        {activeTab === "openings" && (
          <OpeningExplorerPage
            onRegisterCoach={setCoachConfig}
            onOpenCoach={() => setCoachOpen(true)}
          />
        )}
        {activeTab === "settings" && (
          <SettingsPage
            onSettingsChanged={(s) => {
              setSettings(s);
              if (s.selected_model) setSelectedModel(s.selected_model);
            }}
          />
        )}
      </main>

      <AiCoachDrawer
        open={coachOpen}
        contextKey={`${activeTab}:${coachConfig?.subtitle || ""}`}
        onClose={() => setCoachOpen(false)}
        title={coachConfig?.title || "AI Chess Coach"}
        subtitle={coachConfig?.subtitle || ""}
        quickPrompts={coachConfig?.quickPrompts || []}
        onAsk={coachConfig?.onAsk}
        selectedModel={selectedModel}
        onModelMeta={setLastModelMeta}
      />
    </div>
  );
}
