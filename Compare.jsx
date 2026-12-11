import { useState } from "react";
import PaperPicker from "../components/PaperPicker.jsx";
import { ComparisonResult, DownloadButton } from "../components/Results.jsx";
import { Button, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";
import { useAction, useReadyPapers } from "../services/hooks.js";

export default function Compare() {
  const library = useReadyPapers();
  const [selected, setSelected] = useState([]);
  const compare = useAction(api.compare);

  return (
    <>
      <PageHeader title="Compare papers" intro="Methods, datasets, metrics, results and limitations side by side." />
      <PaperPicker library={library} selected={selected} onChange={(ids) => { setSelected(ids); compare.reset(); }} max={5} legend="Choose 2 to 5 papers" />
      <div className="my-4 flex flex-wrap gap-3">
        <Button disabled={selected.length < 2 || compare.loading} onClick={() => compare.run(selected)}>
          Compare {selected.length} papers
        </Button>
        {compare.data && <DownloadButton analysis={compare.data} />}
      </div>
      <ErrorBox message={compare.error} />
      {compare.loading && <Loading label="Comparing (this can take a minute)" />}
      {compare.data && <ComparisonResult result={compare.data.result} />}
    </>
  );
}
