import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";

/** Run an action and track loading / error / result. */
export function useAction(action) {
  const [state, setState] = useState({ data: null, error: "", loading: false });
  const run = async (...args) => {
    setState((s) => ({ ...s, error: "", loading: true }));
    try {
      const data = await action(...args);
      setState({ data, error: "", loading: false });
      return data;
    } catch (error) {
      setState({ data: null, error: error.message, loading: false });
      return null;
    }
  };
  const reset = useCallback(() => setState({ data: null, error: "", loading: false }), []);
  return { ...state, run, reset };
}

/** Papers that are ready to analyse (used by the paper pickers). */
export function useReadyPapers() {
  const [state, setState] = useState({ papers: [], error: "", loading: true });
  useEffect(() => {
    api
      .papers({ status: "ready", page_size: 100, sort: "title", order: "asc" })
      .then((page) => setState({ papers: page.items, error: "", loading: false }))
      .catch((error) => setState({ papers: [], error: error.message, loading: false }));
  }, []);
  return state;
}
