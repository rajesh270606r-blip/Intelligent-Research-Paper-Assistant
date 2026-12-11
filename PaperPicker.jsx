import { Link } from "react-router-dom";
import { Card, Empty, ErrorBox, Loading } from "./ui.jsx";

export default function PaperPicker({ library, selected, onChange, max, legend }) {
  if (library.loading) return <Loading label="Loading papers" />;
  if (library.error) return <ErrorBox message={library.error} />;
  if (!library.papers.length) {
    return (
      <Empty title="No processed papers yet">
        <Link to="/library" className="text-accent underline">
          Upload a PDF
        </Link>{" "}
        to get started.
      </Empty>
    );
  }
  const toggle = (id) =>
    onChange(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id]);
  return (
    <Card>
      <fieldset>
        <legend className="mb-2 text-sm font-bold">{legend}</legend>
        <div className="max-h-52 space-y-1 overflow-y-auto">
          {library.papers.map((paper) => (
            <label key={paper.id} className="flex cursor-pointer gap-3 rounded-lg px-2 py-1.5 text-sm hover:bg-paper">
              <input
                type="checkbox"
                checked={selected.includes(paper.id)}
                disabled={!selected.includes(paper.id) && selected.length >= max}
                onChange={() => toggle(paper.id)}
              />
              <span>{paper.title}</span>
            </label>
          ))}
        </div>
      </fieldset>
    </Card>
  );
}
