import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { serviceLabels } from "./admin/serviceLabels";
import { sampleData } from "./admin/sampleData";

const languageLabels: Record<string, string> = {
  te: "Telugu",
  hi: "Hindi",
  en: "English",
  mixed: "Mixed",
};

const languageColors = ["#2563eb", "#16a34a", "#f59e0b", "#9333ea"];

function AdminPage() {
  const { stats } = sampleData;

  const statCards = [
    {
      title: "Total Requests",
      value: stats.totalRequests.toLocaleString(),
      description: "All customer requests",
    },
    {
      title: "Bookings",
      value: stats.bookings.toLocaleString(),
      description: "Confirmed bookings",
    },
    {
      title: "Emergencies",
      value: stats.emergencies.toLocaleString(),
      description: "Emergency requests",
    },
    {
      title: "Average Reply Time",
      value: `${stats.averageReplyTimeSeconds} sec`,
      description: "Sample metric",
    },
  ];

  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 sm:text-3xl">
            Admin Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Overview of customer requests and activity.
          </p>
        </div>

        <span className="w-fit rounded-full bg-amber-100 px-3 py-1 text-sm font-semibold text-amber-800">
          Sample data
        </span>
      </div>

      {/* Dashboard Statistics */}
      <section
        aria-label="Dashboard statistics"
        className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {statCards.map((card) => (
          <article
            key={card.title}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="text-sm font-medium text-slate-600">
              {card.title}
            </h2>
            <p className="mt-3 text-2xl font-bold text-slate-900">
              {card.value}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {card.description}
            </p>
          </article>
        ))}
      </section>

      {/* City and Service Charts */}
      <section className="mb-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Requests by City */}
        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Requests by City
          </h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sampleData.requestsByCity}
                layout="vertical"
                margin={{ top: 5, right: 15, left: 5, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="city"
                  width={85}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip />
                <Bar
                  dataKey="requests"
                  name="Requests"
                  fill="#2563eb"
                  radius={[0, 5, 5, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>

        {/* Requests by Service */}
        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Requests by Service
          </h2>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sampleData.requestsByService}
                margin={{ top: 5, right: 10, left: -15, bottom: 65 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="service"
                  tickFormatter={(value) => serviceLabels[value] ?? value}
                  interval={0}
                  angle={-35}
                  textAnchor="end"
                  height={85}
                  tick={{ fontSize: 10 }}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip
                  labelFormatter={(label) =>
                    serviceLabels[String(label)] ?? String(label)
                  }
                />
                <Bar
                  dataKey="requests"
                  name="Requests"
                  fill="#16a34a"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      {/* Language Mix */}
      <section className="mb-6 grid grid-cols-1 gap-6">
        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Language Mix
          </h2>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={sampleData.languageMix}
                  dataKey="requests"
                  nameKey="language"
                  cx="50%"
                  cy="50%"
                  innerRadius={40}
                  outerRadius={85}
                >
                  {sampleData.languageMix.map((entry, index) => (
                    <Cell
                      key={entry.language}
                      fill={languageColors[index % languageColors.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value, name) => [
                    `${value} requests`,
                    languageLabels[String(name)] ?? String(name),
                  ]}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3">
            {sampleData.languageMix.map((entry, index) => {
              const total = sampleData.languageMix.reduce(
                (sum, item) => sum + item.requests,
                0
              );

              const percentage =
                total > 0
                  ? ((entry.requests / total) * 100).toFixed(0)
                  : "0";

              return (
                <div
                  key={entry.language}
                  className="flex items-center gap-2 text-sm"
                >
                  <span
                    className="h-3 w-3 shrink-0 rounded-full"
                    style={{
                      backgroundColor:
                        languageColors[index % languageColors.length],
                    }}
                  />

                  <span className="text-slate-700">
                    {languageLabels[entry.language] ?? entry.language}
                  </span>

                  <span className="ml-auto font-semibold text-slate-900">
                    {percentage}%
                  </span>
                </div>
              );
            })}
          </div>
        </article>
      </section>


      {/* Requests by Hour */}
      <section className="grid grid-cols-1 gap-6">
        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Requests by Hour
          </h2>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={sampleData.requestsByHour}
                margin={{ top: 5, right: 15, left: -15, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="requests"
                  name="Requests"
                  stroke="#16a34a"
                  strokeWidth={3}
                  dot={{ r: 4 }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>
    </main>
  );
}

export default AdminPage;

