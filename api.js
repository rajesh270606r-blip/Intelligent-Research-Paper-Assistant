// Every call to the backend goes through this file.
import axios from "axios";
import { errorMessage } from "./format.js";

const TOKEN_KEY = "ra_token";

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export const http = axios.create({ baseURL: "/api/v1", timeout: 600_000 });

http.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && tokenStore.get()) {
      tokenStore.clear();
      window.dispatchEvent(new Event("auth-expired"));
    }
    return Promise.reject(new Error(errorMessage(error)));
  },
);

const data = (promise) => promise.then((response) => response.data);

export const api = {
  login: (body) => data(http.post("/auth/login", body)),
  register: (body) => data(http.post("/auth/register", body)),
  logout: () => data(http.post("/auth/logout")),
  me: () => data(http.get("/auth/me")),
  stats: () => data(http.get("/papers/stats")),
  papers: (params, signal) => data(http.get("/papers", { params, signal })),
  paper: (id) => data(http.get(`/papers/${id}`)),
  updatePaper: (id, body) => data(http.patch(`/papers/${id}`, body)),
  deletePaper: (id) => data(http.delete(`/papers/${id}`)),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return data(http.post("/papers", form));
  },
  ask: (question, paper_ids) => data(http.post("/chat", { question, paper_ids })),
  summary: (paper_id, refresh = false) => data(http.post("/analyses/summary", { paper_id, refresh })),
  compare: (paper_ids, refresh = false) => data(http.post("/analyses/comparison", { paper_ids, refresh })),
  gaps: (paper_ids, refresh = false) => data(http.post("/analyses/gaps", { paper_ids, refresh })),
  analyses: () => data(http.get("/analyses")),
  analysis: (id) => data(http.get(`/analyses/${id}`)),
  downloadReport: async (id, kind) => {
    const blob = await data(http.get(`/analyses/${id}/report`, { responseType: "blob" }));
    const url = URL.createObjectURL(blob);
    const link = Object.assign(document.createElement("a"), { href: url, download: `${kind}-report.md` });
    link.click();
    URL.revokeObjectURL(url);
  },
};
