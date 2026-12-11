import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { DownloadButton, SummaryResult } from "../components/Results.jsx";
import { Badge, Button, Card, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";
import { useAction } from "../services/hooks.js";

function MetadataForm({ paper, onSaved }) {
  const [form, setForm] = useState({ title: paper.title, authors: paper.authors.join(", "), year: paper.year ?? "" });
  const save = useAction(async () => {
    const updated = await api.updatePaper(paper.id, {
      title: form.title,
      authors: form.authors.split(",").map((a) => a.trim()).filter(Boolean),
      year: form.year === "" ? null : Number(form.year),
    });
    onSaved(updated);
  });
  return (
    <form
      className="mt-3 grid gap-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        save.run();
      }}
    >
      {[
        ["title", "Title", "text"],
        ["authors", "Authors (comma separated)", "text"],
        ["year", "Year", "number"],
      ].map(([key, text, type]) => (
        <label key={key} className={`text-sm font-semibold ${key === "title" ? "sm:col-span-2" : ""}`}>
          {text}
          <input
            className="field mt-1"
            type={type}
            required={key === "title"}
            value={form[key]}
            onChange={(e) => setForm({ ...form, [key]: e.target.value })}
          />
        </label>
      ))}
      <div className="sm:col-span-2">
        <Button type="submit" variant="secondary" disabled={save.loading}>
          Save details
        </Button>
        <ErrorBox message={save.error} />
      </div>
    </form>
  );
}

export default function PaperDetail() {
  const { paperId } = useParams();
  const [paper, setPaper] = useState(null);
  const [error, setError] = useState("");
  const summary = useAction(api.summary);
  const { reset } = summary;

  useEffect(() => {
    let timer;
    let active = true;
    setPaper(null);
    setError("");
    reset();
    const load = () =>
      api
        .paper(paperId)
        .then((data) => {
          if (!active) return;
          setPaper(data);
          if (data.status === "processing") timer = setTimeout(load, 2000);
        })
        .catch((e) => active && setError(e.message));
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [paperId, reset]);

  if (error) return <ErrorBox message={error} />;
  if (!paper) return <Loading />;

  return (
    <>
      <PageHeader title={paper.title} intro={[paper.authors.join(", "), paper.year, paper.doi].filter(Boolean).join(" · ")} />
      <Card>
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <Badge tone={paper.status === "ready" ? "good" : paper.status === "failed" ? "bad" : "info"}>{paper.status}</Badge>
          {paper.page_count} pages · {paper.char_count.toLocaleString()} characters
        </p>
        <ErrorBox message={paper.error} />
        {paper.abstract && <p className="mt-3 text-sm leading-relaxed">{paper.abstract}</p>}
        {paper.sections.length > 0 && (
          <p className="mt-3 flex flex-wrap gap-1.5">
            {paper.sections.map((section) => (
              <Badge key={section}>{section}</Badge>
            ))}
          </p>
        )}
        <details className="mt-4">
          <summary className="cursor-pointer text-sm font-semibold text-accent">Correct the title, authors or year</summary>
          <MetadataForm
            key={paper.id}
            paper={paper}
            onSaved={(updated) => {
              setPaper(updated);
              reset();
            }}
          />
        </details>
      </Card>

      <div className="mt-6 mb-4 flex flex-wrap items-center gap-3">
        <h2 className="mr-auto text-2xl font-semibold">Summary</h2>
        {summary.data && <DownloadButton analysis={summary.data} />}
        <Button disabled={paper.status !== "ready" || summary.loading} onClick={() => summary.run(paper.id, Boolean(summary.data))}>
          {summary.data ? "Regenerate" : "Generate summary"}
        </Button>
      </div>
      <ErrorBox message={summary.error} />
      {summary.loading && <Loading label="Reading the paper and checking evidence" />}
      {summary.data && !summary.loading && <SummaryResult result={summary.data.result} />}
    </>
  );
}
