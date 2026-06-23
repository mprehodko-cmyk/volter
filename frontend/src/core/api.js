import { API_BASE } from "./config.js";

export async function api(path, options = {}) {
  const init = {
    method: options.method || "GET",
    credentials: "include",
    headers: {},
  };
  if (options.body instanceof FormData) {
    init.body = options.body;
  } else if (options.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }

  const response = await fetch(`${API_BASE}${path}`, init);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : await response.text();

  if (!response.ok) {
    const error = new Error(data?.detail || data?.error || response.statusText || "Ошибка запроса");
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}
