import { useState } from "react";
import CountChart from "../components/CountChart.jsx";
import PaperPicker from "../components/PaperPicker.jsx";
import { DownloadButton, GapsResult } from "../components/Results.jsx";
import { Button, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";
import { label } from "../services/format.js";
import { useAction, useReadyPapers } from "../services/hooks.js";

export default function Gaps() {
  const library = useReadyPapers();
  const [selected, setSelected] = useState([]);
  const gaps = useAction(api.gaps);
  const chart = Object.entries(gaps.data?.result.category_counts ?? {}).map(([category, count]) => ({
    category: label(category),
    count,
  }));

  return (
    <>
      <PageHeader title="Research gaps" intro="Limitations are extracted, grouped, and turned into candidate gaps." />
      <PaperPicker library={library} selected={selected} onChange={(ids) => { setSelected(ids); gaps.reset(); }} max={8} legend="Choose 1 to 8 papers (3 or more works best)" />
      <div className="my-4 flex flex-wrap gap-3">
        <Button disabled={!selected.length || gaps.loading} onClick={() => gaps.run(selected)}>
          Find candidate gaps
        </Button>
        {gaps.data && <DownloadButton analysis={gaps.data} />}
      </div>
      <ErrorBox message={gaps.error} />
      {gaps.loading && <Loading label="Extracting limitations (this can take a few minutes)" />}
      {gaps.data && (
        <div className="space-y-4">
          {chart.length > 0 && <CountChart title="Limitations by category" data={chart} category="category" unit="Limitations" />}
          <GapsResult result={gaps.data.result} />
        </div>
      )}
    </>
  );
}
