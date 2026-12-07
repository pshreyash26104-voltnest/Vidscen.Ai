import React, { useEffect, useState } from "react";
import Dashboard from "./components/Dashboard";
import LandingPage from "./components/LandingPage";

function getViewFromLocation() {
  if (typeof window === "undefined") return "landing";
  const hash = window.location.hash.toLowerCase();
  const path = window.location.pathname.toLowerCase();
  if (hash === "#/dashboard" || hash === "#dashboard" || path === "/dashboard") {
    return "dashboard";
  }
  return "landing";
}

export default function App() {
  const [dark, setDark] = useState(true);
  const [view, setView] = useState(getViewFromLocation);

  useEffect(() => {
    function handleHashChange() {
      setView(getViewFromLocation());
    }
    window.addEventListener("hashchange", handleHashChange);
    window.addEventListener("popstate", handleHashChange);
    return () => {
      window.removeEventListener("hashchange", handleHashChange);
      window.removeEventListener("popstate", handleHashChange);
    };
  }, []);

  function navigateTo(nextView) {
    setView(nextView);
    const targetHash = nextView === "dashboard" ? "#/dashboard" : "#/";
    if (window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (view === "dashboard") {
    return (
      <Dashboard
        dark={dark}
        onToggleTheme={() => setDark((prev) => !prev)}
        onBackToHome={() => navigateTo("landing")}
      />
    );
  }

  return (
    <LandingPage
      dark={dark}
      onToggleTheme={() => setDark((prev) => !prev)}
      onGetStarted={() => navigateTo("dashboard")}
    />
  );
}
