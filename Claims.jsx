// A claim plus the exact quotes and page numbers that support it.
import { Link } from "react-router-dom";

export function Claim({ claim }) {
  return (
    <li className="border-l-2 border-accent/40 pl-3">
      <p className="text-sm leading-relaxed">{claim.text}</p>
      <details className="mt-1">
        <summary className="cursor-pointer text-xs font-semibold text-accent">
          Evidence: {[...new Set(claim.citations.map((c) => `p. ${c.page}`))].join(", ")}
        </summary>
        <ul className="mt-2 space-y-2">
          {claim.citations.map((c) => (
            <li key={`${c.chunk_id}-${c.quote}`} className="rounded-lg bg-mark px-3 py-2 text-xs">
              <q>{c.quote}</q>
              <p className="mt-1 text-muted">
                <Link to={`/papers/${c.paper_id}`} className="underline">
                  {c.paper_title}
                </Link>
                , page {c.page}, {c.section}
              </p>
            </li>
          ))}
        </ul>
      </details>
    </li>
  );
}

export function ClaimList({ claims, empty = "Not found in the analysed passages." }) {
  if (!claims.length) return <p className="text-sm text-muted italic">{empty}</p>;
  return (
    <ul className="space-y-3">
      {claims.map((claim, index) => (
        <Claim key={index} claim={claim} />
      ))}
    </ul>
  );
}

export function Rejected({ count }) {
  if (!count) return null;
  return (
    <p className="mt-3 text-xs text-muted">
      {count} AI statement{count === 1 ? " was" : "s were"} removed because the evidence could not be verified.
    </p>
  );
}
