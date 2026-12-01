import React from "react";

const STATUS_MAP = {
  New: "bg-blue-50 text-blue-700 border-blue-200",
  Contacted: "bg-indigo-50 text-indigo-700 border-indigo-200",
  Qualified: "bg-teal-50 text-teal-700 border-teal-200",
  Unqualified: "bg-slate-100 text-slate-600 border-slate-200",
  Converted: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Archived: "bg-slate-100 text-slate-500 border-slate-200",
  "Opted In": "bg-emerald-50 text-emerald-700 border-emerald-200",
  Pending: "bg-amber-50 text-amber-700 border-amber-200",
  "Pending Approval": "bg-amber-50 text-amber-700 border-amber-200",
  Assigned: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Reassigned: "bg-blue-50 text-blue-700 border-blue-200",
  "Needs Review": "bg-amber-50 text-amber-700 border-amber-200",
  "Opted Out": "bg-red-50 text-red-700 border-red-200",
  Available: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Busy: "bg-amber-50 text-amber-700 border-amber-200",
  "On Leave": "bg-red-50 text-red-700 border-red-200",
  Completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Overdue: "bg-red-50 text-red-700 border-red-200",
  "Closed Won": "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Closed Lost": "bg-red-50 text-red-700 border-red-200",
};

export function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        STATUS_MAP[status] || "bg-slate-100 text-slate-700 border-slate-200"
      }`}
    >
      {status}
    </span>
  );
}
