import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import CountChart from "../components/CountChart.jsx";
import { Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui.jsx";
import { api } from "../services/api.js";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.stats().then(setStats).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <PageHeader title="Dashboard" intro="Your research library at a glance." />
      <ErrorBox message={error} />
      {!stats && !error && <Loading />}
      {stats && (
        <>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {[
              ["Papers", stats.papers],
              ["Ready to analyse", stats.ready],
              ["Pages", stats.pages],
              ["Saved reports", stats.analyses],
            ].map(([name, value]) => (
              <Card key={name}>
                <dt className="text-xs font-semibold text-muted">{name}</dt>
                <dd className="mt-1 text-3xl font-semibold">{value}</dd>
              </Card>
            ))}
          </dl>
          {stats.ready === 0 ? (
            <div className="mt-6">
              <Empty title="Start by uploading a paper">
                <Link to="/library" className="text-accent underline">
                  Open the library
                </Link>
              </Empty>
            </div>
          ) : (
            <div className="mt-6 grid gap-4 lg:grid-cols-2">
              <CountChart title="Papers by year" data={stats.by_year} category="year" unit="Papers" />
              <CountChart title="Passages by section" data={stats.by_section} category="section" unit="Passages" />
            </div>
          )}
        </>
      )}
    </>
  );
}
