"use client";

import { TicketOption } from "@/lib/state";

type Props = {
  ticket: TicketOption;
};

function formatTime(value?: string) {
  if (!value) return "—";
  const isoMatch = value.match(/T(\d{2}:\d{2})/);
  return isoMatch ? isoMatch[1] : value;
}

function formatDuration(minutes?: number | null) {
  if (!minutes) return "";
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  if (mins === 0) return `${hours}h`;
  return `${hours}h ${mins}m`;
}

function formatPrice(price: number, currency: string) {
  const symbol = currency === "EUR" ? "€" : currency === "GBP" ? "£" : currency === "USD" ? "$" : currency;
  return `${symbol}${price.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;
}

export function InlineTicketCard({ ticket }: Props) {
  const departureTime = formatTime(ticket.departure_time);
  const arrivalTime = formatTime(ticket.arrival_time);
  const duration = formatDuration(ticket.duration_minutes);
  const stops = ticket.stops ?? 0;
  const stopsText = stops === 0 ? "Direct" : stops === 1 ? "1 Change" : `${stops} Changes`;

  return (
    <div className="bg-surface-dark rounded-xl p-4 border border-surface-lighter hover:border-travel-500/40 transition-all duration-200 hover:shadow-lg hover:shadow-travel-500/5">
      {/* Carrier row */}
      <div className="flex items-center gap-2 mb-4">
        {ticket.carrier_logo_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={ticket.carrier_logo_url}
            alt={ticket.carrier || "Carrier"}
            className="h-6 object-contain bg-white/90 rounded px-1.5 py-0.5"
            onError={(e) => {
              // Hide broken images
              e.currentTarget.style.display = 'none';
            }}
          />
        ) : null}
        {(!ticket.carrier_logo_url || ticket.carrier) && (
          <span className="text-sm font-medium text-slate-300">
            {ticket.carrier || ticket.travel_mode || "Route"}
          </span>
        )}
      </div>

      {/* Time and duration row */}
      <div className="flex items-center justify-between gap-4">
        {/* Timeline section */}
        <div className="flex items-center gap-3 flex-1">
          {/* Departure */}
          <div className="text-left min-w-[50px]">
            <div className="text-xl font-bold text-white tracking-tight">{departureTime}</div>
          </div>

          {/* Duration line with centered badge */}
          <div className="flex-1 relative flex items-center">
            {/* Left dot */}
            <div className="w-2 h-2 rounded-full bg-travel-500 flex-shrink-0" />
            
            {/* Dashed line */}
            <div className="flex-1 border-t border-dashed border-slate-500 mx-1" />
            
            {/* Duration badge - centered on the line */}
            {duration && (
              <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 bg-surface-dark px-2 py-0.5">
                <span className="text-xs font-medium text-slate-400 whitespace-nowrap">
                  {duration}
                </span>
              </div>
            )}
            
            {/* Right dot */}
            <div className="w-2 h-2 rounded-full bg-travel-500 flex-shrink-0" />
          </div>

          {/* Arrival */}
          <div className="text-right min-w-[50px]">
            <div className="text-xl font-bold text-white tracking-tight">{arrivalTime}</div>
          </div>
        </div>

        {/* Price button */}
        {ticket.booking_link ? (
          <a
            href={ticket.booking_link}
            target="_blank"
            rel="noopener noreferrer"
            className="px-5 py-2.5 rounded-lg bg-travel-600 hover:bg-travel-500 text-white font-semibold transition-all text-sm shadow-sm hover:shadow-md hover:shadow-travel-500/20 ml-4"
          >
            {formatPrice(ticket.price, ticket.currency)}
          </a>
        ) : (
          <div className="px-5 py-2.5 rounded-lg bg-surface-lighter text-slate-300 font-semibold text-sm ml-4">
            {formatPrice(ticket.price, ticket.currency)}
          </div>
        )}
      </div>

      {/* Stops info */}
      <div className="mt-3 pt-3 border-t border-surface-lighter/50">
        <span className="text-xs text-slate-500">{stopsText}</span>
      </div>
    </div>
  );
}
