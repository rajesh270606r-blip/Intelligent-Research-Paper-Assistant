import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ComparisonResult, DownloadButton, GapsResult, SummaryResult } from "../components/Results.jsx";
import { Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";
import { label } from "../services/format.js";

const views = { summary: SummaryResult, comparison: ComparisonResult, gaps: GapsResult };

export default function Reports() {
  const { reportId } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setData(null);
    setError("");
    (reportId ? api.analysis(reportId) : api.analyses())
      .then((result) => active && setData({ id: reportId, result }))
      .catch((e) => active && setError(e.message));
    return () => {
      active = false;
    };
  }, [reportId]);

  if (error) return <ErrorBox message={error} />;
  if (!data || data.id !== reportId) return <Loading />;

  if (reportId) {
    const View = views[data.result.kind];
    return (
      <>
        <PageHeader title={`${label(data.result.kind)} report`}>
          <DownloadButton analysis={data.result} />
        </PageHeader>
        <View result={data.result.result} />
      </>
    );
  }

  return (
    <>
      <PageHeader title="Reports" intro="Saved analyses. Reopening one costs no AI quota." />
      {!data.result.length && <Empty title="No saved reports yet" />}
      <ul className="space-y-3">
        {data.result.map((report) => (
          <li key={report.id}>
            <Card>
              <Link to={`/reports/${report.id}`} className="font-semibold hover:underline">
                {label(report.kind)}: {report.titles.join(" vs ")}
              </Link>
              <p className="text-xs text-muted">{new Date(report.created_at).toLocaleString()}</p>
            </Card>
          </li>
        ))}
      </ul>
    </>
  );
}
