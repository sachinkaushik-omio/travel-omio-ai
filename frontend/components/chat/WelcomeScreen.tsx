"use client";

type Props = {
  onSuggestionClick: (suggestion: string) => void;
};

const suggestions = [
  "find tickets for Berlin to London tomorrow",
  "I am planning a trip with my family. Can you help find trains from Berlin to Munich on 25th Dec 2025",
  "What is the cheapest non stop train from Berlin to Munich next week",
  "Show me flight from Berlin to Singapore next month for me and my wife",
];

export function WelcomeScreen({ onSuggestionClick }: Props) {
  return (
    <div className="flex flex-col items-center justify-center h-full px-4 animate-fade-in">
      {/* Title */}
      <h1 className="text-5xl font-black text-center mb-4 text-white tracking-tight font-brand">
        omio.ai
      </h1>

      {/* Subtitle */}
      <p className="text-slate-400 text-center max-w-md mb-10 text-sm leading-relaxed">
        Smart travel, simplified. Find the best routes, compare prices across
        trains, buses, and flights—all in one conversation.
      </p>

      {/* Suggestions */}
      <div className="w-full max-w-4xl">
        <p className="text-xs uppercase tracking-wider text-slate-500 mb-4 text-center">
          Try asking
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 auto-rows-fr">
          {suggestions.map((suggestion, idx) => (
            <button
              key={idx}
              onClick={() => onSuggestionClick(suggestion)}
              className="suggestion-chip px-6 py-4 rounded-xl border border-surface-lighter bg-surface-light/50 text-left text-base text-slate-300 hover:text-white transition-all hover:scale-105 h-full min-h-[90px] flex items-center"
            >
              <span className="line-clamp-3">{suggestion}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

