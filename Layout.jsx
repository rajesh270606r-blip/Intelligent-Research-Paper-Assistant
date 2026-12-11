import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const links = [
  ["/", "Dashboard"],
  ["/library", "Library"],
  ["/chat", "Ask"],
  ["/compare", "Compare"],
  ["/gaps", "Research gaps"],
  ["/reports", "Reports"],
];

export default function Layout({ children }) {
  const { user, signOut } = useAuth();
  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:bg-white focus:p-2">
        Skip to content
      </a>
      <aside className="border-b border-line bg-white md:sticky md:top-0 md:flex md:h-screen md:w-60 md:shrink-0 md:flex-col md:border-r md:border-b-0">
        <p className="px-5 pt-4 pb-2 font-display text-xl font-semibold">Research Assistant</p>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col">
          {links.map(([to, text]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `rounded-lg px-3 py-2 text-sm font-medium whitespace-nowrap ${isActive ? "bg-accent text-white" : "hover:bg-paper"}`
              }
            >
              {text}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center justify-between gap-2 border-t border-line px-5 py-3 text-xs text-muted md:mt-auto md:block">
          <p className="truncate">{user.email}</p>
          <button type="button" onClick={signOut} className="font-semibold text-accent hover:underline">
            Sign out
          </button>
        </div>
      </aside>
      <main id="main" className="min-w-0 flex-1 px-4 py-6 sm:px-8">
        <div className="mx-auto max-w-5xl">{children}</div>
      </main>
    </div>
  );
}
