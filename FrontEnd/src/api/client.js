import axios from "axios";

const http = axios.create({ baseURL: `${import.meta.env.VITE_API_URL || "http://localhost:8101"}/api/v1` });
const KEY = "northstar.session";

export const session = {
  get() { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; } },
  set(v) { try { sessionStorage.setItem(KEY, JSON.stringify(v)); } catch { /* ignore */ } },
  clear() { try { sessionStorage.removeItem(KEY); } catch { /* ignore */ } },
};

http.interceptors.request.use((cfg) => {
  const s = session.get();
  if (s?.access_token) cfg.headers.Authorization = `Bearer ${s.access_token}`;
  return cfg;
});

// an expired session or a deactivated account answers 401: drop the session so the app returns to sign-in
http.interceptors.response.use((r) => r, (e) => {
  if (e?.response?.status === 401 && !String(e.config?.url).includes("/auth/login")) session.clear();
  return Promise.reject(e);
});

export const api = {
  get: (url, params) => http.get(url, { params }).then((r) => r.data),
  post: (url, body) => http.post(url, body ?? {}).then((r) => r.data),
  put: (url, body) => http.put(url, body ?? {}).then((r) => r.data),
  del: (url) => http.delete(url).then((r) => r.data),
  upload: (url, file, fields = {}) => {
    const fd = new FormData();
    fd.append("file", file);
    Object.entries(fields).forEach(([k, v]) => v != null && fd.append(k, v));
    return http.post(url, fd).then((r) => r.data);
  },
  /** Fetches a private file with the bearer token and hands it to the browser as a download. */
  download: async (url, name) => {
    const r = await http.get(url, { responseType: "blob" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(r.data);
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  },
};

/** Error shape from the API: {"detail": {"code", "message", ...}}. */
export const errorInfo = (e) => {
  const d = e?.response?.data?.detail;
  if (d && typeof d === "object" && !Array.isArray(d)) return d;
  if (typeof d === "string") return { message: d };
  if (Array.isArray(d)) return { message: d.map((x) => x.msg).join("; ") };
  return { message: e?.message || "Something went wrong" };
};
export const errorText = (e) => errorInfo(e).message;
