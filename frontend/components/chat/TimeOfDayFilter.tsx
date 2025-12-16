"use client";

type TimeOfDay = "night" | "morning" | "afternoon" | "evening";

type Props = {
  label: string;
  value: TimeOfDay[];
  onChange: (value: TimeOfDay[]) => void;
};

const TIME_OF_DAY_OPTIONS: { value: TimeOfDay; label: string; emoji: string; hours: string }[] = [
  { value: "night", label: "Night", emoji: "🌙", hours: "00-06" },
  { value: "morning", label: "Morning", emoji: "🌅", hours: "06-12" },
  { value: "afternoon", label: "Afternoon", emoji: "☀️", hours: "12-18" },
  { value: "evening", label: "Evening", emoji: "🌆", hours: "18-24" },
];

export function TimeOfDayFilter({ label, value, onChange }: Props) {
  const handleToggle = (time: TimeOfDay) => {
    const newValue = value.includes(time)
      ? value.filter((t) => t !== time)
      : [...value, time];
    onChange(newValue);
  };

  const handleClear = () => {
    onChange([]);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <label className="text-xs text-slate-400 font-medium">{label}</label>
        {value.length > 0 && (
          <button
            onClick={handleClear}
            className="text-xs text-travel-400 hover:text-travel-300 transition-colors"
            aria-label={`Clear ${label.toLowerCase()} filter`}
          >
            Clear
          </button>
        )}
      </div>
      <div className="flex gap-2 flex-wrap">
        {TIME_OF_DAY_OPTIONS.map((option) => (
          <button
            key={option.value}
            onClick={() => handleToggle(option.value)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              value.includes(option.value)
                ? "bg-travel-500 text-white"
                : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
            }`}
            aria-label={`${option.label} (${option.hours})`}
            aria-pressed={value.includes(option.value)}
          >
            {option.emoji} {option.label} ({option.hours})
          </button>
        ))}
      </div>
    </div>
  );
}
