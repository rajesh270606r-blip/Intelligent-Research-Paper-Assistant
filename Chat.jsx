import { useState } from "react";
import { Claim, Rejected } from "../components/Claims.jsx";
import PaperPicker from "../components/PaperPicker.jsx";
import { Button, Card, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";
import { useAction, useReadyPapers } from "../services/hooks.js";

function Answer({ answer }) {
  return (
    <Card>
      <h2 className="text-lg font-semibold">{answer.question}</h2>
      {answer.sufficient_evidence ? (
        <ul className="mt-3 space-y-3">
          {answer.statements.map((claim, i) => (
            <Claim key={i} claim={claim} />
          ))}
        </ul>
      ) : (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{answer.message}</p>
      )}
      <Rejected count={answer.rejected_claims} />
      {answer.retrieved.length > 0 && (
        <details className="mt-3">
          <summary className="cursor-pointer text-xs font-semibold text-muted">
            {answer.retrieved.length} passages searched
          </summary>
          <ul className="mt-2 space-y-2">
            {answer.retrieved.map((item, i) => (
              <li key={i} className="rounded-lg bg-paper p-3 text-xs">
                <strong>
                  {item.paper_title}, p. {item.page}
                </strong>
                <p className="mt-1">{item.text}</p>
              </li>
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}

export default function Chat() {
  const library = useReadyPapers();
  const [selected, setSelected] = useState([]);
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState([]);
  const ask = useAction(api.ask);

  const submit = async (event) => {
    event.preventDefault();
    const text = question.trim();
    const answer = await ask.run(text, selected);
    if (answer) {
      setHistory((items) => [{ ...answer, question: text, id: crypto.randomUUID() }, ...items]);
      setQuestion("");
    }
  };

  return (
    <>
      <PageHeader
        title="Ask your papers"
        intro="Each question is answered on its own, using only passages from your uploads."
      />
      <PaperPicker library={library} selected={selected} onChange={setSelected} max={20} legend="Limit to these papers (none selected = whole library)" />
      <form onSubmit={submit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input
          className="field"
          aria-label="Your question"
          placeholder="For example: Which datasets were used?"
          required
          minLength={3}
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <Button type="submit" disabled={ask.loading || !library.papers.length}>
          Ask
        </Button>
      </form>
      <ErrorBox message={ask.error} />
      {ask.loading && <Loading label="Searching and checking evidence" />}
      <div aria-live="polite" className="mt-5 space-y-4">
        {history.map((answer) => (
          <Answer key={answer.id} answer={answer} />
        ))}
      </div>
    </>
  );
}
