import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import Card from "./Card.jsx";

const accents = {
  brand: "bg-brand-50 text-brand-600 ring-brand-100",
  green: "bg-emerald-50 text-emerald-600 ring-emerald-100",
  amber: "bg-amber-50 text-amber-700 ring-amber-100",
  red: "bg-red-50 text-red-600 ring-red-100",
  slate: "bg-slate-100 text-slate-600 ring-slate-200",
};

export default function StatCard({
  label,
  title,
  value,
  detail,
  icon: Icon,
  accent = "brand",
  trend,
}) {
  return (
    <Card className="flex min-h-32 flex-col justify-between">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-slate-500">{label || title}</p>
        {Icon && (
          <span className={`flex h-9 w-9 items-center justify-center rounded-xl ring-1 ring-inset ${accents[accent]}`}>
            <Icon aria-hidden="true" className="h-4 w-4" />
          </span>
        )}
      </div>
      <div className="mt-4 flex items-end justify-between gap-3">
        <p className="text-2xl font-semibold tracking-tight text-slate-950">{value}</p>
        {detail && <p className="text-right text-xs text-slate-500">{detail}</p>}
        {trend && (
          <span className={`inline-flex items-center gap-1 text-xs font-medium ${trend.positive ? "text-emerald-700" : "text-red-700"}`}>
            {trend.positive ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
            {trend.label}
          </span>
        )}
      </div>
    </Card>
  );
}
