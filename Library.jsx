import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";

const PAGE_SIZE = 10;
const tones = { ready: "good", processing: "info", failed: "bad" };

export default function Library() {
  const [query, setQuery] = useState({ q: "", sort: "created_at", page: 1 });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [messages, setMessages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    const controller = new AbortController(); // ignore answers to older searches
    const params = { ...query, page_size: PAGE_SIZE, order: query.sort === "title" ? "asc" : "desc" };
    api
      .papers(params, controller.signal)
      .then((page) => {
        setResult(page);
        setError("");
      })
      .catch((e) => !controller.signal.aborted && setError(e.message));
    return () => controller.abort();
  }, [query, version]);

  // While something is processing, check again every 2 seconds.
  const processing = result?.items.some((p) => p.status === "processing");
  useEffect(() => {
    if (!processing) return undefined;
    const timer = setTimeout(reload, 2000);
    return () => clearTimeout(timer);
  }, [processing, result, reload]);

  const uploadFiles = async (files) => {
    setUploading(true);
    const problems = [];
    for (const file of files) {
      try {
        await api.upload(file);
      } catch (e) {
        problems.push(`${file.name}: ${e.message}`);
      }
      reload();
    }
    setMessages(problems);
    setUploading(false);
  };

  const remove = async (paper) => {
    if (!window.confirm(`Delete "${paper.title}" and its saved reports?`)) return;
    try {
      await api.deletePaper(paper.id);
      setQuery((q) => ({ ...q, page: result.items.length === 1 ? Math.max(1, q.page - 1) : q.page }));
      reload();
    } catch (e) {
      setError(e.message);
    }
  };

  const pages = result ? Math.max(1, Math.ceil(result.total / PAGE_SIZE)) : 1;

  return (
    <>
      <PageHeader title="Library" intro="Upload research papers as PDF files. Page numbers are kept for citations." />
      <label
        className="block cursor-pointer rounded-xl border-2 border-dashed border-accent/40 bg-white px-6 py-8 text-center hover:border-accent focus-within:border-accent"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          if (!uploading) uploadFiles([...e.dataTransfer.files]);
        }}
      >
        <span className="font-semibold">{uploading ? "Uploading…" : "Drop PDF files here, or click to choose"}</span>
        <input
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="sr-only"
          disabled={uploading}
          onChange={(e) => {
            uploadFiles([...e.target.files]);
            e.target.value = "";
          }}
        />
      </label>
      {messages.map((message) => (
        <ErrorBox key={message} message={message} />
      ))}

      <div className="mt-6 mb-3 flex flex-wrap gap-3">
        <input
          className="field max-w-xs"
          type="search"
          aria-label="Search by title"
          placeholder="Search by title"
          maxLength={100}
          value={query.q}
          onChange={(e) => setQuery({ ...query, q: e.target.value, page: 1 })}
        />
        <select
          className="field max-w-48"
          aria-label="Sort papers"
          value={query.sort}
          onChange={(e) => setQuery({ ...query, sort: e.target.value, page: 1 })}
        >
          <option value="created_at">Newest first</option>
          <option value="title">Title A to Z</option>
          <option value="year">Publication year</option>
        </select>
      </div>
      <ErrorBox message={error} />
      {!result && !error && <Loading />}
      {result && !result.items.length && <Empty title={query.q ? "No paper matches your search" : "Your library is empty"} />}

      <ul className="space-y-3">
        {result?.items.map((paper) => (
          <li key={paper.id}>
            <Card className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <h2 className="text-lg font-semibold break-words">
                  <Link to={`/papers/${paper.id}`} className="hover:underline">
                    {paper.title}
                  </Link>
                </h2>
                <p className="text-sm text-muted">
                  {[paper.authors.join(", "), paper.year, paper.page_count && `${paper.page_count} pages`]
                    .filter(Boolean)
                    .join(" · ") || paper.filename}
                </p>
                {paper.error && <p className="mt-1 text-sm text-red-700">{paper.error}</p>}
              </div>
              <div className="flex items-center gap-3">
                <Badge tone={tones[paper.status]}>{paper.status}</Badge>
                <Button variant="danger" disabled={paper.status === "processing"} onClick={() => remove(paper)}>
                  Delete
                </Button>
              </div>
            </Card>
          </li>
        ))}
      </ul>

      {pages > 1 && (
        <nav aria-label="Pages" className="mt-4 flex items-center justify-center gap-3 text-sm">
          <Button variant="secondary" disabled={query.page <= 1} onClick={() => setQuery({ ...query, page: query.page - 1 })}>
            Previous
          </Button>
          Page {query.page} of {pages}
          <Button variant="secondary" disabled={query.page >= pages} onClick={() => setQuery({ ...query, page: query.page + 1 })}>
            Next
          </Button>
        </nav>
      )}
    </>
  );
}
