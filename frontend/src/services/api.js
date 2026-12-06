import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("br_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/auth/login") &&
      !originalRequest.url?.includes("/auth/refresh")
    ) {
      const refreshToken = localStorage.getItem("br_refresh_token");
      if (refreshToken) {
        originalRequest._retry = true;
        try {
          const res = await axios.post(`${API_BASE_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          localStorage.setItem("br_access_token", res.data.access_token);
          localStorage.setItem("br_refresh_token", res.data.refresh_token);
          localStorage.setItem("br_user", JSON.stringify(res.data.user));
          originalRequest.headers.Authorization = `Bearer ${res.data.access_token}`;
          return api(originalRequest);
        } catch {
          localStorage.removeItem("br_access_token");
          localStorage.removeItem("br_refresh_token");
          localStorage.removeItem("br_user");
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

export const getBackendAssetUrl = (path) => {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  const origin = API_BASE_URL.replace(/\/api\/v1\/?$/, "");
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
};
