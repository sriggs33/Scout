interface Props {
  label: string;
  value: number | null;
  max?: number;
}

export default function StatBar({ label, value, max = 1 }: Props) {
  const pct = value != null ? Math.min((value / max) * 100, 100) : 0;
  return (
    <div className="mb-2">
      <div className="flex justify-between text-sm mb-1">
        <span className="text-gray-600">{label}</span>
        <span className="font-medium">{value?.toFixed(2) ?? "—"}</span>
      </div>
      <div className="h-2 bg-gray-200 rounded overflow-hidden">
        <div
          className="h-full bg-blue-500 rounded transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
