export const label = (key) => {
  const text = key.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export function errorMessage(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0];
    return `${label(String(first.loc?.at(-1) ?? "input"))}: ${first.msg}`;
  }
  if (error.code === "ECONNABORTED") return "The request took too long. Please try again.";
  if (!error.response || error.response.status >= 500) {
    return "Cannot reach the server. Check that the backend is running.";
  }
  return "The request failed.";
}
