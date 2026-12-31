import { NavLink } from "react-router-dom";

const navItems = [
  { label: "Chat", to: "/", end: true },
  { label: "Providers", to: "/providers", end: false },
  { label: "Admin", to: "/admin", end: false },
];

export default function NavBar() {
  return (
    <nav
      aria-label="Main navigation"
      className="flex h-14 shrink-0 items-center justify-center border-b border-slate-200 bg-white px-3"
    >
      <div className="flex w-full max-w-5xl items-center justify-center gap-2">
        {navItems.map(({ label, to, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `rounded-lg px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                isActive
                  ? "bg-indigo-100 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
