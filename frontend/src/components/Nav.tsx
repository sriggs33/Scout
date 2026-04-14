import { NavLink } from "react-router-dom";

export default function Nav() {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `px-4 py-2 rounded text-sm font-medium transition ${
      isActive ? "bg-blue-600 text-white" : "text-gray-600 hover:bg-gray-100"
    }`;

  return (
    <nav className="border-b bg-white px-6 py-3 flex items-center gap-2 shadow-sm">
      <span className="font-bold text-xl mr-6 text-blue-700">ScoutDesk</span>
      <NavLink to="/" end className={linkClass}>Search</NavLink>
      <NavLink to="/data" className={linkClass}>Data</NavLink>
    </nav>
  );
}
