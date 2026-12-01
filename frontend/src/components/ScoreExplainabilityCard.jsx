import React from "react";
import { Sparkles } from "lucide-react";

export function ScoreExplainabilityCard({ score, mlProbability, priority, qualificationStatus, explanation = [] }) {
  return (
    <div className="card-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-teal-600" />
          <h3 className="font-semibold text-navy-800">Why This Lead Scored This Way</h3>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-xs text-slate-500">Chance to Close</div>
            <div className="text-lg font-bold text-teal-600">{mlProbability}%</div>
          </div>
          <div className="text-right">
            <div className="text-xs text-slate-500">Overall Score</div>
            <div className="text-2xl font-bold text-navy-800">{score}/100</div>
          </div>
        </div>
      </div>

      <div className="mb-4 flex items-center gap-2 text-xs">
        <span className="px-2.5 py-1 rounded bg-navy-50 text-navy-800 font-medium">
          Priority: {priority}
        </span>
        <span className="px-2.5 py-1 rounded bg-teal-50 text-teal-700 font-medium">
          Status: {qualificationStatus}
        </span>
      </div>

      <div className="space-y-3">
        {explanation.map((item, idx) => {
          const pct = item.max_points > 0 ? Math.min(100, Math.round((item.points / item.max_points) * 100)) : 0;
          return (
            <div key={idx} className="space-y-1">
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>{item.factor}</span>
                <span className="text-navy-800">
                  +{item.points} / {item.max_points} pts
                </span>
              </div>
              <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
                <div
                  className="bg-teal-600 h-2 rounded-full transition-all"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <p className="text-xs text-slate-500">{item.reason}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
