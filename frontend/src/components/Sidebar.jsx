import React from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  Bot,
  Briefcase,
  GitBranch,
  LayoutDashboard,
  PlusCircle,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard, roles: ["admin", "manager", "rep"] },
  { to: "/leads", label: "All Leads", icon: Activity, roles: ["admin", "manager", "rep"] },
  { to: "/leads/new", label: "Add or Scan Lead", icon: PlusCircle, roles: ["admin", "manager", "rep"] },
  { to: "/qualification", label: "Lead Scoring", icon: Sparkles, roles: ["admin", "manager", "rep"] },
  { to: "/assignments", label: "Assign Leads", icon: GitBranch, roles: ["admin", "manager", "rep"] },
  { to: "/representatives", label: "Sales Team", icon: UserCheck, roles: ["admin", "manager", "rep"] },
  { to: "/opportunities", label: "Active Deals", icon: Briefcase, roles: ["admin", "manager", "rep"] },
  { to: "/assistant", label: "AI Copilot", icon: Bot, roles: ["admin", "manager", "rep"] },
  { to: "/analytics", label: "Reports & Insights", icon: BarChart3, roles: ["admin", "manager", "rep"] },
  { to: "/notifications", label: "Alerts & Reminders", icon: Bell, roles: ["admin", "manager", "rep"] },
  { to: "/users", label: "Team & Access", icon: Users, roles: ["admin"] },
  { to: "/hospital-applications", label: "Hospital Applications", icon: Building2, roles: ["admin", "rep"] },
  { to: "/hospital-portal", label: "Hospital Portal", icon: Building2, roles: ["hospital"] },
  { to: "/settings", label: "Settings", icon: Settings, roles: ["admin", "manager", "rep"] },
];

export function Sidebar({ open, onClose }) {
  const { user } = useAuth();
  const visibleItems = NAV_ITEMS.filter((item) => !user || item.roles.includes(user.role));

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-navy-800 text-white flex flex-col transition-transform duration-200 lg:translate-x-0 lg:static lg:shrink-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-navy-700">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-teal-600 flex items-center justify-center shadow">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="font-bold text-base tracking-tight">PharmaLead AI</div>
              <div className="text-[11px] text-teal-300 font-medium">Pharma Sales Assistant</div>
            </div>
          </div>
          <button onClick={onClose} className="lg:hidden text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-teal-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-navy-700 hover:text-white"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-navy-700 text-xs text-slate-300">
          <div className="font-medium text-white truncate">{user?.name}</div>
          <div className="text-teal-300 capitalize">{user?.role === "rep" ? "Sales Representative" : user?.role}</div>
        </div>
      </aside>
    </>
  );
}
