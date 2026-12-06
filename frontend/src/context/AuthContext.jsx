import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import i18n from "../i18n";

const AuthContext = createContext(null);

export const getPortalHomeForRole = (role) => {
  switch (role) {
    case "FARMER":
      return "/farmer";
    case "INSURER_ADMIN":
    case "INSURER_OFFICER":
    case "INVESTIGATOR":
      return "/insurer";
    case "PLATFORM_ADMIN":
      return "/admin";
    default:
      return "/login";
  }
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("br_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("br_access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then((res) => {
        setUser(res.data);
        localStorage.setItem("br_user", JSON.stringify(res.data));
        if (res.data.preferred_language) {
          i18n.changeLanguage(res.data.preferred_language);
          localStorage.setItem("br_lang", res.data.preferred_language);
        }
      })
      .catch(() => {
        localStorage.removeItem("br_access_token");
        localStorage.removeItem("br_refresh_token");
        localStorage.removeItem("br_user");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const persistSession = (data) => {
    localStorage.setItem("br_access_token", data.access_token);
    localStorage.setItem("br_refresh_token", data.refresh_token);
    localStorage.setItem("br_user", JSON.stringify(data.user));
    setUser(data.user);
    if (data.user?.preferred_language) {
      i18n.changeLanguage(data.user.preferred_language);
      localStorage.setItem("br_lang", data.user.preferred_language);
    }
    return data.user;
  };

  const login = async (identifier, password) => {
    const res = await api.post("/auth/login", { identifier, password });
    return persistSession(res.data);
  };

  const registerFarmer = async (payload) => {
    const res = await api.post("/auth/register", payload);
    return persistSession(res.data);
  };

  const logout = () => {
    localStorage.removeItem("br_access_token");
    localStorage.removeItem("br_refresh_token");
    localStorage.removeItem("br_user");
    setUser(null);
  };

  const updateLanguage = async (lang) => {
    i18n.changeLanguage(lang);
    localStorage.setItem("br_lang", lang);
    if (user) {
      try {
        const res = await api.patch("/auth/me", { preferred_language: lang });
        setUser(res.data);
        localStorage.setItem("br_user", JSON.stringify(res.data));
      } catch {
        // Keep local language change even if offline
      }
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        registerFarmer,
        logout,
        updateLanguage,
        setUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
