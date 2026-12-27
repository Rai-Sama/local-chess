import React, { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

export default function CollapsibleCard({
  title,
  icon: Icon,
  iconClass = "text-emerald-400",
  badge = null,
  headerRight = null,
  defaultOpen = true,
  className = "",
  bodyClass = "p-3.5",
  children,
}) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={`rounded-xl border border-slate-800 bg-slate-900 ${className}`}>
      <div
        onClick={() => setOpen((o) => !o)}
        className="flex cursor-pointer select-none items-center justify-between gap-2 px-3.5 py-2.5 hover:bg-slate-800/40 rounded-t-xl"
      >
        <div className="flex items-center gap-2 min-w-0">
          {open ? (
            <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
          )}
          {Icon && <Icon className={`h-4 w-4 shrink-0 ${iconClass}`} />}
          <h3 className="truncate text-xs font-semibold text-white">{title}</h3>
          {badge && (
            <span className="shrink-0 rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
              {badge}
            </span>
          )}
        </div>
        {headerRight && (
          <div onClick={(e) => e.stopPropagation()} className="flex items-center gap-2 shrink-0">
            {headerRight}
          </div>
        )}
      </div>
      {open && <div className={`border-t border-slate-800/80 ${bodyClass}`}>{children}</div>}
    </div>
  );
}
