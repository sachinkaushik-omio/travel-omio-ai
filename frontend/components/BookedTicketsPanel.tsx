"use client";

import { BookedTicket } from "@/lib/state";

type Props = {
  tickets: BookedTicket[];
  isLoading?: boolean;
  error?: string | null;
  onClose: () => void;
  onAsk: (ticket: BookedTicket) => void;
  onManage: (ticket: BookedTicket) => void;
};

function formatTime(value?: string) {
  if (!value) return "—";
  const isoMatch = value.match(/T(\d{2}:\d{2})/);
  return isoMatch ? isoMatch[1] : value;
}

function formatDate(value?: string) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleDateString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
    });
  } catch {
    return value;
  }
}

function currencySymbol(currency: string) {
  if (currency === "EUR") return "€";
  if (currency === "GBP") return "£";
  if (currency === "USD") return "$";
  return currency;
}

export function BookedTicketsPanel({
  tickets,
  isLoading,
  error,
  onClose,
  onAsk,
  onManage,
}: Props) {
  return (
    <div className="fixed top-0 right-0 z-50 h-screen w-96 border-l border-surface-lighter bg-surface-dark/95 backdrop-blur-sm flex flex-col panel-slide shadow-2xl">
      {/* Panel header - clickable to close, matching left sidebar Menu button behavior */}
      <div className="flex flex-col gap-1 p-2">
        <button
          onClick={onClose}
          className="w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
          aria-label="Toggle booked tickets panel"
        >
          <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16.5 6v.75m0 3v.75m0 3v.75m0 3V18m-9-5.25h5.25M7.5 15h3M3.375 5.25c-.621 0-1.125.504-1.125 1.125v3.026a2.999 2.999 0 0 1 0 5.198v3.026c0 .621.504 1.125 1.125 1.125h17.25c.621 0 1.125-.504 1.125-1.125v-3.026a2.999 2.999 0 0 1 0-5.198V6.375c0-.621-.504-1.125-1.125-1.125H3.375Z" />
          </svg>
          <span className="text-sm font-medium truncate">Booked Tickets</span>
          {tickets.length > 0 && (
            <span className="ml-auto w-5 h-5 rounded-full bg-accent-500 text-white text-xs flex items-center justify-center font-medium">
              {tickets.length}
            </span>
          )}
        </button>
      </div>

      {/* Panel content */}
      <div className="flex-1 overflow-y-auto px-3 pb-3">
        {isLoading ? (
          <div className="text-center py-8">
            <div className="w-8 h-8 rounded-full border-2 border-travel-500 border-t-transparent animate-spin mx-auto" />
            <p className="text-xs text-slate-400 mt-2">Loading…</p>
          </div>
        ) : error ? (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
            {error}
          </div>
        ) : tickets.length === 0 ? (
          <div className="text-center py-8">
            <div className="w-10 h-10 rounded-lg bg-surface-light mx-auto mb-2 flex items-center justify-center">
              <svg
                className="w-5 h-5 text-slate-500"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1.5}
                  d="M15 5v2m0 4v2m0 4v2M5 5a2 2 0 00-2 2v3a2 2 0 110 4v3a2 2 0 002 2h14a2 2 0 002-2v-3a2 2 0 110-4V7a2 2 0 00-2-2H5z"
                />
              </svg>
            </div>
            <p className="text-xs text-slate-400">No booked tickets yet</p>
          </div>
        ) : (
          <div className="space-y-3">
            {tickets.map((t) => (
              <div
                key={t.id}
                className="rounded-lg bg-surface-light border border-surface-lighter overflow-hidden hover:border-travel-500/40 transition-all"
              >
                <div className="px-4 py-3">
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="text-sm font-semibold text-white">
                      {t.origin} → {t.destination}
                    </div>
                    <div className="text-sm font-semibold text-travel-400 flex-shrink-0">
                      {currencySymbol(t.currency)} {t.price.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-xs text-slate-400 space-y-0.5">
                    <div>
                      {formatDate(t.departure_time)} • {formatTime(t.departure_time)}–{formatTime(t.arrival_time)}
                    </div>
                    <div>
                      <span className="capitalize">{t.travel_mode}</span>
                      {t.carrier ? ` • ${t.carrier}` : ""}
                    </div>
                    <div>
                      <span className="text-slate-300">{t.booking_reference}</span> • <span className="capitalize">{t.status}</span>
                    </div>
                  </div>
                </div>

                <div className="px-4 py-2.5 border-t border-surface-lighter/50 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => onAsk(t)}
                    className="px-3 py-1.5 rounded-md bg-travel-600 hover:bg-travel-500 text-white text-xs font-medium transition-colors"
                  >
                    Ask
                  </button>
                  <button
                    type="button"
                    onClick={() => onManage(t)}
                    className="px-3 py-1.5 rounded-md border border-surface-lighter text-slate-200 hover:bg-surface-lighter text-xs font-medium transition-colors"
                  >
                    Manage
                  </button>
                  {t.booking_link && (
                    <a
                      href={t.booking_link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="ml-auto px-2 py-1.5 text-xs text-slate-400 hover:text-white transition-colors"
                    >
                      View
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}


