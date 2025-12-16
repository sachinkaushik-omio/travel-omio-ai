"use client";

import { TicketOption } from "@/lib/state";

type Props = {
  ticket: TicketOption;
};

function formatTime(value?: string) {
  if (!value) return "—";
  // If backend sends ISO timestamps, show HH:MM. Otherwise, show as-is.
  const isoMatch = value.match(/T(\d{2}:\d{2})/);
  return isoMatch ? isoMatch[1] : value;
}

function formatDuration(minutes?: number | null) {
  if (!minutes) return null;
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  if (mins === 0) return `${hours}h`;
  return `${hours}h ${mins}m`;
}

function getTravelModeIcon(mode?: string | null) {
  const modeLC = mode?.toLowerCase() || "";
  
  if (modeLC.includes("train")) {
    return (
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M8 18V6a2 2 0 012-2h4a2 2 0 012 2v12M8 18h8M8 18l-2 3m10-3l2 3M12 10v.01M9 6h6" />
      </svg>
    );
  }
  
  if (modeLC.includes("bus")) {
    return (
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M8 17h.01M16 17h.01M6 3h12a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2zM4 11h16M8 21v-2m8 2v-2" />
      </svg>
    );
  }
  
  if (modeLC.includes("flight") || modeLC.includes("plane")) {
    return (
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M6 12L3.269 3.126A59.768 59.768 0 0121.485 12 59.77 59.77 0 013.27 20.876L5.999 12zm0 0h7.5" />
      </svg>
    );
  }
  
  // Default transport icon
  return (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 18.75a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m3 0h6m-9 0H3.375a1.125 1.125 0 01-1.125-1.125V14.25m17.25 4.5a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m3 0h1.125c.621 0 1.129-.504 1.09-1.124a17.902 17.902 0 00-3.213-9.193 2.056 2.056 0 00-1.58-.86H14.25M16.5 18.75h-2.25m0-11.177v-.958c0-.568-.422-1.048-.987-1.106a48.554 48.554 0 00-10.026 0 1.106 1.106 0 00-.987 1.106v7.635m12-6.677v6.677m0 4.5v-4.5m0 0h-12" />
    </svg>
  );
}

export function TicketCard({ ticket }: Props) {
  const duration = formatDuration(ticket.duration_minutes);
  
  return (
    <div className="rounded-xl bg-surface-light border border-surface-lighter overflow-hidden hover:border-travel-500/40 transition-all hover:shadow-lg hover:shadow-travel-500/5">
      {/* Header: Carrier & Price */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-surface-lighter/50">
        <div className="flex items-center gap-3 min-w-0">
          {ticket.carrier_logo_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={ticket.carrier_logo_url}
              alt={ticket.carrier || "Carrier"}
              className="w-8 h-8 rounded-lg bg-white/10 object-contain p-1"
            />
          ) : (
            <div className="w-8 h-8 rounded-lg bg-surface-lighter flex items-center justify-center text-slate-400">
              {getTravelModeIcon(ticket.travel_mode)}
            </div>
          )}
          <div className="min-w-0">
            <div className="text-sm font-medium text-white truncate">
              {ticket.carrier || "Direct Route"}
            </div>
            <div className="text-xs text-slate-500 capitalize">
              {ticket.travel_mode || "Transport"}
            </div>
          </div>
        </div>
        <div className="text-right">
          <div className="text-lg font-semibold text-travel-400">
            {ticket.currency === "EUR" ? "€" : ticket.currency} {ticket.price.toFixed(2)}
          </div>
          <div className="text-xs text-slate-500">per person</div>
        </div>
      </div>

      {/* Timeline Section */}
      <div className="px-4 py-4">
        <div className="flex items-center justify-between">
          {/* Departure */}
          <div className="text-center">
            <div className="text-xl font-semibold text-white tracking-tight">
              {formatTime(ticket.departure_time)}
            </div>
            <div className="text-xs text-slate-500 uppercase tracking-wide mt-0.5">
              Dep
            </div>
          </div>

          {/* Timeline with Duration */}
          <div className="flex-1 mx-4 relative">
            <div className="border-t border-dashed border-slate-600 w-full" />
            {duration && (
              <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 bg-surface-light px-2">
                <span className="text-xs font-medium text-slate-400 whitespace-nowrap">
                  {duration}
                </span>
              </div>
            )}
          </div>

          {/* Arrival */}
          <div className="text-center">
            <div className="text-xl font-semibold text-white tracking-tight">
              {formatTime(ticket.arrival_time)}
            </div>
            <div className="text-xs text-slate-500 uppercase tracking-wide mt-0.5">
              Arr
            </div>
          </div>
        </div>
      </div>

      {/* Action Button */}
      {ticket.booking_link && (
        <div className="px-4 pb-4">
          <a
            href={ticket.booking_link}
            target="_blank"
            rel="noopener noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-travel-600 hover:bg-travel-500 text-white text-sm font-medium py-2.5 transition-all hover:shadow-md hover:shadow-travel-500/20"
          >
            View Details
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
            </svg>
          </a>
        </div>
      )}
    </div>
  );
}
