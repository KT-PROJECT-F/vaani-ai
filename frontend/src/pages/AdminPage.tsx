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
      value: `${stats.averageReplyTime} min`,
      description: "Average response time",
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

      <section className="mb-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Requests by City
          </h2>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sampleData.requestsByCity}
                margin={{ top: 5, right: 10, left: -15, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar
                  dataKey="requests"
                  name="Requests"
                  fill="#2563eb"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-5 text-lg font-semibold text-slate-900">
            Language Mix
          </h2>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={sampleData.languageMix}
                  dataKey="requests"
                  nameKey="language"
                  cx="50%"
                  cy="45%"
                  outerRadius="75%"
                  label={({ name, percent }) =>
                    `${languageLabels[String(name)] ?? name} ${(
                      (percent ?? 0) * 100
                    ).toFixed(0)}%`
                  }
                >
                  {sampleData.languageMix.map((entry, index) => (
                    <Cell
                      key={entry.language}
                      fill={languageColors[index % languageColors.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value) => [value, "Requests"]}
                  labelFormatter={(label) =>
                    languageLabels[String(label)] ?? String(label)
                  }
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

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
