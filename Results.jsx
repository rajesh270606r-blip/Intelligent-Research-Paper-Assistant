// How each kind of saved analysis is displayed (used by pages and by Reports).
import { api } from "../services/api.js";
import { useAction } from "../services/hooks.js";
import { label } from "../services/format.js";
import { ClaimList, Rejected } from "./Claims.jsx";
import { Badge, Button, Card, Empty, ErrorBox } from "./ui.jsx";

export function DownloadButton({ analysis }) {
  const download = useAction(api.downloadReport);
  return (
    <>
      <Button variant="secondary" disabled={download.loading} onClick={() => download.run(analysis.id, analysis.kind)}>
        Download report (.md)
      </Button>
      <ErrorBox message={download.error} />
    </>
  );
}

export function SummaryResult({ result }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {Object.entries(result.sections).map(([name, claims]) => (
        <Card key={name}>
          <h3 className="mb-3 text-lg font-semibold">{label(name)}</h3>
          <ClaimList claims={claims} />
        </Card>
      ))}
      <p className="text-xs text-muted lg:col-span-2">
        Based on {result.passages_used} of {result.passages_total} passages.
      </p>
      <Rejected count={result.rejected_claims} />
    </div>
  );
}

export function ComparisonResult({ result }) {
  return (
    <div className="space-y-4">
      {result.table.map((row) => (
        <Card key={row.aspect}>
          <h3 className="mb-3 text-lg font-semibold">{label(row.aspect)}</h3>
          <div className="grid gap-5" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(15rem, 1fr))" }}>
            {row.cells.map((claims, index) => (
              <div key={result.papers[index].paper_id}>
                <h4 className="mb-2 text-sm font-bold">{result.papers[index].title}</h4>
                <ClaimList claims={claims} />
              </div>
            ))}
          </div>
        </Card>
      ))}
      {["similarities", "differences"].map((key) => (
        <Card key={key}>
          <h3 className="mb-3 text-lg font-semibold">{label(key)}</h3>
          <ClaimList claims={result[key]} empty="No cross-paper statement passed verification." />
        </Card>
      ))}
      <Rejected count={result.rejected_claims} />
    </div>
  );
}

export function GapsResult({ result }) {
  return (
    <div className="space-y-4">
      <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">{result.caveat}</p>
      {!result.gaps.length && <Empty title={result.message} />}
      {result.gaps.map((gap) => (
        <Card key={gap.title}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h3 className="text-lg font-semibold">{gap.title}</h3>
            <Badge tone={gap.paper_count > 1 ? "good" : "warn"}>{gap.support}</Badge>
          </div>
          <p className="mt-2 text-sm">
            <strong>AI-written hypothesis: </strong>
            {gap.description}
          </p>
          <div className="mt-3 grid gap-4 text-sm sm:grid-cols-2">
            {[
              ["Research questions", gap.research_questions],
              ["Possible directions", gap.suggested_directions],
            ].map(([title, items]) => (
              <div key={title}>
                <h4 className="font-bold">{title} (AI suggestions)</h4>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted">Based on limitations {gap.limitation_ids.join(", ")} below.</p>
        </Card>
      ))}
      <Card>
        <h3 className="mb-3 text-lg font-semibold">Limitations found</h3>
        {!result.limitations.length && <p className="text-sm text-muted">None passed verification.</p>}
        <ul className="space-y-4">
          {result.limitations.map((item) => (
            <li key={item.id}>
              <p className="mb-1 flex flex-wrap items-center gap-2 text-xs">
                <strong>{item.id}</strong>
                <Badge tone="info">{label(item.category)}</Badge>
                <Badge>{item.stated_by_authors ? "Stated by authors" : "AI interpretation"}</Badge>
                <span className="text-muted">{item.paper_title}</span>
              </p>
              <ClaimList claims={[item]} />
            </li>
          ))}
        </ul>
        <Rejected count={result.rejected_claims} />
      </Card>
    </div>
  );
}
