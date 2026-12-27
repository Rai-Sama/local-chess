import React, { useEffect, useState } from "react";
import { api } from "./api";
import Navbar from "./components/Navbar";
import AnalyzePage from "./pages/AnalyzePage";
import PlayersImportPage from "./pages/PlayersImportPage";
import InsightsPage from "./pages/InsightsPage";
import OpeningExplorerPage from "./pages/OpeningExplorerPage";
import SettingsPage from "./pages/SettingsPage";

export default function App() {
  const [activeTab, setActiveTab] = useState("analyze");
  const [openGameId, setOpenGameId] = useState(null);
  const [settings, setSettings] = useState({ fleet: [], selected_model: "auto" });
  const [selectedModel, setSelectedModel] = useState("auto");
  const [lastModelMeta, setLastModelMeta] = useState(null);

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setSelectedModel(s.selected_model || "auto");
    }).catch(() => {});
  }, []);

  function handleSelectModel(val) {
    setSelectedModel(val);
    api.saveSettings({ selected_model: val }).catch(() => {});
  }

  function handleOpenGame(gameId) {
    setOpenGameId(gameId);
    setActiveTab("analyze");
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        fleet={settings.fleet}
        selectedModel={selectedModel}
        onSelectModel={handleSelectModel}
        lastModelMeta={lastModelMeta}
      />
      <main>
        {activeTab === "analyze" && (
          <AnalyzePage
            initialGameId={openGameId}
            selectedModel={selectedModel}
            onModelMeta={setLastModelMeta}
          />
        )}
        {activeTab === "players" && <PlayersImportPage onOpenGame={handleOpenGame} />}
        {activeTab === "insights" && (
          <InsightsPage selectedModel={selectedModel} onModelMeta={setLastModelMeta} />
        )}
        {activeTab === "openings" && (
          <OpeningExplorerPage selectedModel={selectedModel} onModelMeta={setLastModelMeta} />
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
    </div>
  );
}
