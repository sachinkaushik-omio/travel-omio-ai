"use client";

import { useState, useMemo, useEffect, useRef } from "react";
import { TicketOption, RouteInfo, TravelMode } from "@/lib/state";
import { InlineTicketCard } from "./InlineTicketCard";

type Props = {
  tickets: TicketOption[];
  routeInfo?: RouteInfo;
  isLoading?: boolean;
};

const ITEMS_PER_PAGE = 5;

type SortOption = "recommended" | "cheapest" | "fastest" | "earliest" | "latest" | "fewest-changes";

type TimeOfDay = "night" | "morning" | "afternoon" | "evening";

type FilterState = {
  priceMin: number | null;
  priceMax: number | null;
  maxDuration: number | null; // in minutes
  maxChanges: number | null; // null = any
  departureTimesOfDay: TimeOfDay[];
  arrivalTimesOfDay: TimeOfDay[];
  carriers: string[];
};

function getTravelModeIcon(mode: TravelMode, size: "small" | "large" = "small") {
  const sizeClass = size === "large" ? "w-8 h-8" : "w-5 h-5";
  
  switch (mode) {
    case "train":
      return (
        <svg
          className={sizeClass}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M8 3.1V7a4 4 0 0 0 8 0V3.1" />
          <path d="m9 15-1-1" />
          <path d="m15 15 1-1" />
          <path d="M9 19c-2.8 0-5-2.2-5-5v-4a8 8 0 0 1 16 0v4c0 2.8-2.2 5-5 5Z" />
          <path d="m8 19-2 3" />
          <path d="m16 19 2 3" />
        </svg>
      );
    case "bus":
      return (
        <svg
          className={sizeClass}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M4 6 2 7" />
          <path d="M10 6h4" />
          <path d="m22 7-2-1" />
          <rect width="16" height="16" x="4" y="3" rx="2" />
          <path d="M4 11h16" />
          <path d="M8 15h.01" />
          <path d="M16 15h.01" />
          <path d="M6 19v2" />
          <path d="M18 21v-2" />
        </svg>
      );
    case "flight":
      return (
        <svg className={sizeClass} fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5Z" />
        </svg>
      );
  }
}

function getGlobeIcon(size: "small" | "large" = "small") {
  const sizeClass = size === "large" ? "w-8 h-8" : "w-5 h-5";
  return (
    <svg className={sizeClass} fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9m-9 9a9 9 0 019-9" />
    </svg>
  );
}

function normalizeTravelMode(mode?: string | null): TravelMode | null {
  if (!mode) return null;
  const normalized = mode.toLowerCase();
  if (normalized.includes("train") || normalized.includes("rail")) return "train";
  if (normalized.includes("bus") || normalized.includes("coach")) return "bus";
  if (normalized.includes("flight") || normalized.includes("plane") || normalized.includes("air")) return "flight";
  return null;
}

function formatDate(dateStr?: string) {
  if (!dateStr) return "";
  try {
    const date = new Date(dateStr);
    return date.toLocaleDateString("en-US", {
      weekday: "short",
      month: "short",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

function formatPrice(price: number, currency: string) {
  const symbol = currency === "EUR" ? "€" : currency === "GBP" ? "£" : currency === "USD" ? "$" : currency;
  return `${symbol}${price.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;
}

function formatDuration(minutes: number) {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  if (mins === 0) return `${hours}h`;
  return `${hours}h${mins.toString().padStart(2, "0")}m`;
}

function formatPassengers(routeInfo?: RouteInfo): string {
  if (!routeInfo) return "";
  const parts: string[] = [];
  const adults = routeInfo.adults ?? 0;
  const children = routeInfo.children ?? 0;
  const infants = routeInfo.infants ?? 0;

  if (adults > 0) {
    parts.push(`${adults} adult${adults > 1 ? "s" : ""}`);
  }
  if (children > 0) {
    parts.push(`${children} child${children > 1 ? "ren" : ""}`);
  }
  if (infants > 0) {
    parts.push(`${infants} infant${infants > 1 ? "s" : ""}`);
  }
  return parts.join(", ");
}

// Parse time (departure or arrival) to minutes since midnight for sorting/filtering
function parseTime(timeStr?: string): number | null {
  if (!timeStr) return null;
  // Try ISO format first (e.g., "2024-01-15T14:30:00")
  const isoMatch = timeStr.match(/T(\d{2}):(\d{2})/);
  if (isoMatch) {
    return parseInt(isoMatch[1], 10) * 60 + parseInt(isoMatch[2], 10);
  }
  // Try HH:MM format
  const timeMatch = timeStr.match(/^(\d{1,2}):(\d{2})/);
  if (timeMatch) {
    return parseInt(timeMatch[1], 10) * 60 + parseInt(timeMatch[2], 10);
  }
  return null;
}

// Backwards compatibility alias
function parseDepartureTime(timeStr?: string): number | null {
  return parseTime(timeStr);
}

function getTimeOfDay(minutes: number): TimeOfDay | null {
  if (minutes >= 0 && minutes < 360) return "night"; // 00:00-06:00
  if (minutes >= 360 && minutes < 720) return "morning"; // 06:00-12:00
  if (minutes >= 720 && minutes < 1080) return "afternoon"; // 12:00-18:00
  if (minutes >= 1080 && minutes < 1440) return "evening"; // 18:00-24:00
  return null;
}

// Extract unique carriers from tickets
function getUniqueCarriers(tickets: TicketOption[]): string[] {
  const carriers = new Set<string>();
  tickets.forEach((ticket) => {
    if (ticket.carrier) {
      carriers.add(ticket.carrier);
    }
  });
  return Array.from(carriers).sort();
}

type ModeStats = {
  count: number;
  minPrice: number;
  minDuration: number;
  currency: string;
};

const SORT_OPTIONS: { value: SortOption; label: string }[] = [
  { value: "recommended", label: "Recommended" },
  { value: "cheapest", label: "Cheapest" },
  { value: "fastest", label: "Fastest" },
  { value: "earliest", label: "Earliest Departure" },
  { value: "latest", label: "Latest Departure" },
  { value: "fewest-changes", label: "Fewest Changes" },
];

function SortDropdown({
  sortOption,
  setSortOption,
}: {
  sortOption: SortOption;
  setSortOption: (option: SortOption) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const selectedLabel = SORT_OPTIONS.find((o) => o.value === sortOption)?.label || "Recommended";

  return (
    <div className="flex items-center gap-2 flex-shrink-0" ref={dropdownRef}>
      <span className="text-sm text-slate-400 font-medium whitespace-nowrap">Sort:</span>
      <div className="relative">
        <button
          onClick={() => setIsOpen(!isOpen)}
          className="flex items-center justify-between gap-2 bg-surface-lighter text-slate-200 text-sm rounded-lg px-3 py-2 border border-surface-lighter hover:border-travel-500/40 focus:border-travel-500 focus:outline-none transition-colors cursor-pointer w-[180px]"
        >
          <span className="text-left truncate">{selectedLabel}</span>
          <svg
            className={`w-4 h-4 text-slate-400 transition-transform flex-shrink-0 ${isOpen ? "rotate-180" : ""}`}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </button>

        {isOpen && (
          <div className="absolute left-0 top-full mt-1 z-50 bg-surface-lighter border border-surface-lighter rounded-lg shadow-xl overflow-hidden w-[180px]">
            {SORT_OPTIONS.map((option) => (
              <button
                key={option.value}
                onClick={() => {
                  setSortOption(option.value);
                  setIsOpen(false);
                }}
                className={`w-full px-3 py-2.5 text-sm text-left flex items-center gap-2 transition-colors ${
                  sortOption === option.value
                    ? "bg-travel-500/20 text-travel-400"
                    : "text-slate-200 hover:bg-surface-dark/50"
                }`}
              >
                {sortOption === option.value && (
                  <svg className="w-4 h-4 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                )}
                <span className={sortOption === option.value ? "" : "ml-6"}>{option.label}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export function InlineTicketResults({ tickets, routeInfo, isLoading }: Props) {
  const [activeMode, setActiveMode] = useState<TravelMode | "all">("all");
  const [currentPage, setCurrentPage] = useState(1);
  const [sortOption, setSortOption] = useState<SortOption>("recommended");
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<FilterState>({
    priceMin: null,
    priceMax: null,
    maxDuration: null,
    maxChanges: null,
    departureTimesOfDay: [],
    arrivalTimesOfDay: [],
    carriers: [],
  });

  // Group tickets by travel mode and calculate stats
  const { groupedTickets, modeStats } = useMemo(() => {
    const grouped: Record<TravelMode, TicketOption[]> = {
      train: [],
      bus: [],
      flight: [],
    };
    const stats: Record<TravelMode, ModeStats> = {
      train: { count: 0, minPrice: Infinity, minDuration: Infinity, currency: "EUR" },
      bus: { count: 0, minPrice: Infinity, minDuration: Infinity, currency: "EUR" },
      flight: { count: 0, minPrice: Infinity, minDuration: Infinity, currency: "EUR" },
    };

    tickets.forEach((ticket) => {
      const mode = normalizeTravelMode(ticket.travel_mode);
      if (mode) {
        grouped[mode].push(ticket);
        stats[mode].count++;
        stats[mode].currency = ticket.currency;
        if (ticket.price < stats[mode].minPrice) {
          stats[mode].minPrice = ticket.price;
        }
        if (ticket.duration_minutes && ticket.duration_minutes < stats[mode].minDuration) {
          stats[mode].minDuration = ticket.duration_minutes;
        }
      }
    });

    return { groupedTickets: grouped, modeStats: stats };
  }, [tickets]);

  // Get tickets for active mode
  const modeFilteredTickets = useMemo(() => {
    if (activeMode === "all") return tickets;
    return groupedTickets[activeMode];
  }, [activeMode, tickets, groupedTickets]);

  // Calculate price range and available carriers from mode-filtered tickets
  const { priceRange, availableCarriers } = useMemo(() => {
    if (modeFilteredTickets.length === 0) {
      return { priceRange: { min: 0, max: 1000 }, availableCarriers: [] };
    }
    const prices = modeFilteredTickets.map((t) => t.price);
    return {
      priceRange: { min: Math.min(...prices), max: Math.max(...prices) },
      availableCarriers: getUniqueCarriers(modeFilteredTickets),
    };
  }, [modeFilteredTickets]);

  // Apply additional filters
  const filteredTickets = useMemo(() => {
    return modeFilteredTickets.filter((ticket) => {
      // Price filter
      if (filters.priceMin !== null && ticket.price < filters.priceMin) return false;
      if (filters.priceMax !== null && ticket.price > filters.priceMax) return false;

      // Duration filter
      if (filters.maxDuration !== null) {
        if (!ticket.duration_minutes || ticket.duration_minutes > filters.maxDuration) return false;
      }

      // Changes/stops filter
      if (filters.maxChanges !== null) {
        const stops = ticket.stops ?? 0;
        if (stops > filters.maxChanges) return false;
      }

      // Departure time of day filter
      if (filters.departureTimesOfDay.length > 0) {
        const depTime = parseTime(ticket.departure_time);
        if (depTime === null) return false;
        const timeOfDay = getTimeOfDay(depTime);
        if (!timeOfDay || !filters.departureTimesOfDay.includes(timeOfDay)) return false;
      }

      // Arrival time of day filter
      if (filters.arrivalTimesOfDay.length > 0) {
        const arrTime = parseTime(ticket.arrival_time);
        if (arrTime === null) return false;
        const timeOfDay = getTimeOfDay(arrTime);
        if (!timeOfDay || !filters.arrivalTimesOfDay.includes(timeOfDay)) return false;
      }

      // Carrier filter
      if (filters.carriers.length > 0) {
        if (!ticket.carrier || !filters.carriers.includes(ticket.carrier)) return false;
      }

      return true;
    });
  }, [modeFilteredTickets, filters]);

  // Apply sorting
  const sortedTickets = useMemo(() => {
    const sorted = [...filteredTickets];
    
    switch (sortOption) {
      case "recommended":
        // Sort by price, then duration, then stops
        sorted.sort((a, b) => {
          if (a.price !== b.price) return a.price - b.price;
          const aDur = a.duration_minutes ?? Infinity;
          const bDur = b.duration_minutes ?? Infinity;
          if (aDur !== bDur) return aDur - bDur;
          const aStops = a.stops ?? 0;
          const bStops = b.stops ?? 0;
          return aStops - bStops;
        });
        break;

      case "cheapest":
        sorted.sort((a, b) => a.price - b.price);
        break;

      case "fastest":
        sorted.sort((a, b) => {
          const aDur = a.duration_minutes ?? Infinity;
          const bDur = b.duration_minutes ?? Infinity;
          return aDur - bDur;
        });
        break;

      case "earliest":
        sorted.sort((a, b) => {
          const aTime = parseDepartureTime(a.departure_time) ?? Infinity;
          const bTime = parseDepartureTime(b.departure_time) ?? Infinity;
          return aTime - bTime;
        });
        break;

      case "latest":
        sorted.sort((a, b) => {
          const aTime = parseDepartureTime(a.departure_time) ?? -Infinity;
          const bTime = parseDepartureTime(b.departure_time) ?? -Infinity;
          return bTime - aTime;
        });
        break;

      case "fewest-changes":
        sorted.sort((a, b) => {
          const aStops = a.stops ?? 0;
          const bStops = b.stops ?? 0;
          return aStops - bStops;
        });
        break;
    }
    
    return sorted;
  }, [filteredTickets, sortOption]);

  // Pagination
  const totalPages = Math.ceil(sortedTickets.length / ITEMS_PER_PAGE);
  const paginatedTickets = sortedTickets.slice(
    (currentPage - 1) * ITEMS_PER_PAGE,
    currentPage * ITEMS_PER_PAGE
  );

  // Reset page when mode, sort, or filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [activeMode, sortOption, filters]);

  // Reset page when mode changes
  const handleModeChange = (mode: TravelMode | "all") => {
    setActiveMode(mode);
  };

  // Count active filters
  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.priceMin !== null || filters.priceMax !== null) count++;
    if (filters.maxDuration !== null) count++;
    if (filters.maxChanges !== null) count++;
    if (filters.departureTimesOfDay.length > 0) count++;
    if (filters.arrivalTimesOfDay.length > 0) count++;
    if (filters.carriers.length > 0) count++;
    return count;
  }, [filters]);

  // Clear all filters
  const clearFilters = () => {
    setFilters({
      priceMin: null,
      priceMax: null,
      maxDuration: null,
      maxChanges: null,
      departureTimesOfDay: [],
      arrivalTimesOfDay: [],
      carriers: [],
    });
  };

  const modes: TravelMode[] = ["train", "bus", "flight"];
  const modeLabels: Record<TravelMode, string> = {
    train: "Trains",
    bus: "Buses",
    flight: "Flights",
  };

  if (isLoading) {
    return (
      <div className="bg-surface-light rounded-2xl p-6 my-4 border border-surface-lighter">
        <div className="flex items-center justify-center py-8">
          <div className="flex flex-col items-center gap-3">
            <div className="w-12 h-12 rounded-full border-2 border-travel-500 border-t-transparent animate-spin" />
            <p className="text-slate-300 text-sm">Searching for the best routes...</p>
          </div>
        </div>
      </div>
    );
  }

  if (tickets.length === 0) {
    return null;
  }

  return (
    <div className="bg-surface-light rounded-2xl overflow-hidden my-4 border border-surface-lighter shadow-lg">
      {/* Route Header */}
      <div className="bg-gradient-to-r from-surface-dark to-surface-dark/80 px-5 py-3 border-b border-surface-lighter">
        <div className="flex items-center gap-4">
          {/* Travel illustration - dynamic based on active mode */}
          <div className="w-12 h-12 rounded-full bg-gradient-to-br from-travel-500/20 to-travel-600/20 flex items-center justify-center flex-shrink-0 ring-1 ring-travel-500/30">
            <div className="text-travel-400">
              {activeMode === "all" ? getGlobeIcon("large") : getTravelModeIcon(activeMode, "large")}
            </div>
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">
              {routeInfo?.origin || "Origin"} → {routeInfo?.destination || "Destination"}
            </h3>
            <p className="text-sm text-slate-400">
              {formatDate(routeInfo?.departureDate) || "Travel date"}
              {formatPassengers(routeInfo) && `, ${formatPassengers(routeInfo)}`}
            </p>
          </div>
        </div>
      </div>

      {/* Travel Mode Tabs */}
      <div className="flex border-b border-surface-lighter bg-surface-dark/50">
        {modes.map((mode) => {
          const stats = modeStats[mode];
          const hasResults = stats.count > 0;
          const isActive = activeMode === mode;

          return (
            <button
              key={mode}
              onClick={() => hasResults && handleModeChange(mode)}
              disabled={!hasResults}
              className={`flex-1 px-4 py-3 flex flex-col items-center gap-1 border-b-2 transition-all ${
                isActive
                  ? "border-travel-500 bg-travel-500/10"
                  : hasResults
                  ? "border-transparent hover:bg-surface-lighter/50"
                  : "border-transparent opacity-40 cursor-not-allowed"
              }`}
            >
              <div className={`flex items-center gap-2 ${isActive ? "text-travel-400" : "text-slate-400"}`}>
                {getTravelModeIcon(mode)}
                <span className="font-semibold text-sm">{modeLabels[mode]}</span>
              </div>
              {hasResults ? (
                <span className={`text-xs ${isActive ? "text-travel-400" : "text-slate-500"}`}>
                  {formatPrice(stats.minPrice, stats.currency)} • {formatDuration(stats.minDuration === Infinity ? 0 : stats.minDuration)}
                </span>
              ) : (
                <span className="text-xs text-slate-600">—</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Sort and Filter Toolbar */}
      <div className="flex items-center gap-3 px-4 py-3 bg-surface-dark/30 border-b border-surface-lighter/50">
        {/* Custom Sort Dropdown */}
        <SortDropdown sortOption={sortOption} setSortOption={setSortOption} />

        {/* Filters Button */}
        <button
          onClick={() => setShowFilters(!showFilters)}
          className="flex items-center gap-2.5 px-4 py-2 rounded-lg bg-surface-lighter hover:bg-surface-lighter/80 border border-surface-lighter hover:border-travel-500/40 text-slate-200 text-sm font-medium transition-colors flex-shrink-0"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z" />
          </svg>
          Filters
          {activeFilterCount > 0 && (
            <span className="ml-0.5 px-2 py-0.5 rounded-full bg-travel-500 text-white text-xs font-semibold">
              {activeFilterCount}
            </span>
          )}
        </button>

        {/* Results count */}
        <span className="ml-auto text-sm text-slate-500 whitespace-nowrap">
          {sortedTickets.length} result{sortedTickets.length !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Filter Panel */}
      {showFilters && (
        <div className="px-4 py-4 bg-surface-dark/50 border-b border-surface-lighter/50 space-y-4">
          {/* Changes/Stops */}
          <div>
            <label className="text-xs text-slate-400 font-medium block mb-2">Changes</label>
            <div className="flex gap-2">
              {[0, 1, null].map((maxChanges) => (
                <button
                  key={maxChanges ?? "any"}
                  onClick={() => setFilters({ ...filters, maxChanges })}
                  className={`flex-1 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                    filters.maxChanges === maxChanges
                      ? "bg-travel-500 text-white"
                      : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
                  }`}
                >
                  {maxChanges === 0 ? "Direct" : maxChanges === 1 ? "Up to 1" : "Any"}
                </button>
              ))}
            </div>
          </div>

          {/* Max Duration */}
          <div>
            <label className="text-xs text-slate-400 font-medium block mb-2">Max Duration</label>
            <div className="flex gap-2">
              {[120, 240, 360, null].map((duration) => (
                <button
                  key={duration ?? "any"}
                  onClick={() => setFilters({ ...filters, maxDuration: duration })}
                  className={`flex-1 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                    filters.maxDuration === duration
                      ? "bg-travel-500 text-white"
                      : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
                  }`}
                >
                  {duration ? `≤${duration / 60}h` : "Any"}
                </button>
              ))}
            </div>
          </div>

          {/* Departure Time */}
          <div>
            <label className="text-xs text-slate-400 font-medium block mb-2">Departure Time</label>
            <div className="flex gap-2 flex-wrap">
              {(["night", "morning", "afternoon", "evening"] as TimeOfDay[]).map((time) => (
                <button
                  key={time}
                  onClick={() => {
                    const newTimes = filters.departureTimesOfDay.includes(time)
                      ? filters.departureTimesOfDay.filter((t) => t !== time)
                      : [...filters.departureTimesOfDay, time];
                    setFilters({ ...filters, departureTimesOfDay: newTimes });
                  }}
                  className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors capitalize ${
                    filters.departureTimesOfDay.includes(time)
                      ? "bg-travel-500 text-white"
                      : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
                  }`}
                >
                  {time === "night" && "🌙 Night (00-06)"}
                  {time === "morning" && "🌅 Morning (06-12)"}
                  {time === "afternoon" && "☀️ Afternoon (12-18)"}
                  {time === "evening" && "🌆 Evening (18-24)"}
                </button>
              ))}
            </div>
          </div>

          {/* Arrival Time */}
          <div>
            <label className="text-xs text-slate-400 font-medium block mb-2">Arrival Time</label>
            <div className="flex gap-2 flex-wrap">
              {(["night", "morning", "afternoon", "evening"] as TimeOfDay[]).map((time) => (
                <button
                  key={time}
                  onClick={() => {
                    const newTimes = filters.arrivalTimesOfDay.includes(time)
                      ? filters.arrivalTimesOfDay.filter((t) => t !== time)
                      : [...filters.arrivalTimesOfDay, time];
                    setFilters({ ...filters, arrivalTimesOfDay: newTimes });
                  }}
                  className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors capitalize ${
                    filters.arrivalTimesOfDay.includes(time)
                      ? "bg-travel-500 text-white"
                      : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
                  }`}
                >
                  {time === "night" && "🌙 Night (00-06)"}
                  {time === "morning" && "🌅 Morning (06-12)"}
                  {time === "afternoon" && "☀️ Afternoon (12-18)"}
                  {time === "evening" && "🌆 Evening (18-24)"}
                </button>
              ))}
            </div>
          </div>

          {/* Price Range Slider */}
          <div>
            <label className="text-xs text-slate-400 font-medium block mb-2">
              Price Range: {formatPrice(filters.priceMin ?? priceRange.min, modeFilteredTickets[0]?.currency ?? "EUR")} – {formatPrice(filters.priceMax ?? priceRange.max, modeFilteredTickets[0]?.currency ?? "EUR")}
            </label>
            <div className="relative pt-2 pb-1">
              <div className="relative h-2 bg-surface-lighter rounded-full">
                {/* Track fill between min and max */}
                <div
                  className="absolute h-2 bg-travel-500 rounded-full"
                  style={{
                    left: `${((filters.priceMin ?? priceRange.min) - priceRange.min) / (priceRange.max - priceRange.min) * 100}%`,
                    right: `${100 - ((filters.priceMax ?? priceRange.max) - priceRange.min) / (priceRange.max - priceRange.min) * 100}%`
                  }}
                />
              </div>
              {/* Min handle */}
              <input
                type="range"
                min={priceRange.min}
                max={priceRange.max}
                step={Math.max(1, Math.round((priceRange.max - priceRange.min) / 100))}
                value={filters.priceMin ?? priceRange.min}
                onChange={(e) => {
                  const newMin = parseFloat(e.target.value);
                  const currentMax = filters.priceMax ?? priceRange.max;
                  setFilters({ 
                    ...filters, 
                    priceMin: newMin <= currentMax ? newMin : currentMax,
                    priceMax: newMin <= currentMax ? currentMax : newMin
                  });
                }}
                className="slider-triangle absolute top-0 left-0 w-full h-2 appearance-none bg-transparent pointer-events-none [&::-webkit-slider-thumb]:pointer-events-auto [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-0 [&::-webkit-slider-thumb]:h-0 [&::-webkit-slider-thumb]:border-l-[6px] [&::-webkit-slider-thumb]:border-r-[6px] [&::-webkit-slider-thumb]:border-t-[10px] [&::-webkit-slider-thumb]:border-l-transparent [&::-webkit-slider-thumb]:border-r-transparent [&::-webkit-slider-thumb]:border-t-travel-400 [&::-webkit-slider-thumb]:cursor-pointer [&::-webkit-slider-thumb]:-mt-1 [&::-moz-range-thumb]:pointer-events-auto [&::-moz-range-thumb]:appearance-none [&::-moz-range-thumb]:w-0 [&::-moz-range-thumb]:h-0 [&::-moz-range-thumb]:border-l-[6px] [&::-moz-range-thumb]:border-r-[6px] [&::-moz-range-thumb]:border-t-[10px] [&::-moz-range-thumb]:border-l-transparent [&::-moz-range-thumb]:border-r-transparent [&::-moz-range-thumb]:border-t-travel-400 [&::-moz-range-thumb]:cursor-pointer [&::-moz-range-thumb]:border-0"
              />
              {/* Max handle */}
              <input
                type="range"
                min={priceRange.min}
                max={priceRange.max}
                step={Math.max(1, Math.round((priceRange.max - priceRange.min) / 100))}
                value={filters.priceMax ?? priceRange.max}
                onChange={(e) => {
                  const newMax = parseFloat(e.target.value);
                  const currentMin = filters.priceMin ?? priceRange.min;
                  setFilters({ 
                    ...filters, 
                    priceMin: currentMin <= newMax ? currentMin : newMax,
                    priceMax: currentMin <= newMax ? newMax : currentMin
                  });
                }}
                className="slider-triangle absolute top-0 left-0 w-full h-2 appearance-none bg-transparent pointer-events-none [&::-webkit-slider-thumb]:pointer-events-auto [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-0 [&::-webkit-slider-thumb]:h-0 [&::-webkit-slider-thumb]:border-l-[6px] [&::-webkit-slider-thumb]:border-r-[6px] [&::-webkit-slider-thumb]:border-t-[10px] [&::-webkit-slider-thumb]:border-l-transparent [&::-webkit-slider-thumb]:border-r-transparent [&::-webkit-slider-thumb]:border-t-travel-400 [&::-webkit-slider-thumb]:cursor-pointer [&::-webkit-slider-thumb]:-mt-1 [&::-moz-range-thumb]:pointer-events-auto [&::-moz-range-thumb]:appearance-none [&::-moz-range-thumb]:w-0 [&::-moz-range-thumb]:h-0 [&::-moz-range-thumb]:border-l-[6px] [&::-moz-range-thumb]:border-r-[6px] [&::-moz-range-thumb]:border-t-[10px] [&::-moz-range-thumb]:border-l-transparent [&::-moz-range-thumb]:border-r-transparent [&::-moz-range-thumb]:border-t-travel-400 [&::-moz-range-thumb]:cursor-pointer [&::-moz-range-thumb]:border-0"
              />
            </div>
          </div>

          {/* Carriers */}
          {availableCarriers.length > 0 && (
            <div>
              <label className="text-xs text-slate-400 font-medium block mb-2">Carriers</label>
              <div className="flex gap-2 flex-wrap max-h-32 overflow-y-auto">
                {availableCarriers.map((carrier) => (
                  <button
                    key={carrier}
                    onClick={() => {
                      const newCarriers = filters.carriers.includes(carrier)
                        ? filters.carriers.filter((c) => c !== carrier)
                        : [...filters.carriers, carrier];
                      setFilters({ ...filters, carriers: newCarriers });
                    }}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                      filters.carriers.includes(carrier)
                        ? "bg-travel-500 text-white"
                        : "bg-surface-lighter text-slate-400 hover:bg-surface-lighter/80"
                    }`}
                  >
                    {carrier}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Clear Filters */}
          {activeFilterCount > 0 && (
            <button
              onClick={clearFilters}
              className="w-full px-3 py-2 rounded-lg bg-surface-lighter hover:bg-surface-lighter/80 text-slate-300 text-sm font-medium transition-colors"
            >
              Clear All Filters
            </button>
          )}
        </div>
      )}

      {/* Results List */}
      <div className="p-3 space-y-2.5 bg-gradient-to-b from-transparent to-surface-dark/30">
        {paginatedTickets.length === 0 ? (
          <div className="text-center py-8 text-slate-400">
            {modeFilteredTickets.length === 0 ? (
              <p>No results available for this travel mode.</p>
            ) : activeFilterCount > 0 ? (
              <div className="flex flex-col items-center gap-3">
                <svg className="w-12 h-12 text-slate-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z" />
                </svg>
                <div>
                  <p className="font-medium text-white mb-1">No matches found</p>
                  <p className="text-sm">Try adjusting your filters</p>
                </div>
                <button
                  onClick={clearFilters}
                  className="mt-2 px-4 py-2 rounded-lg bg-travel-600 hover:bg-travel-500 text-white text-sm font-medium transition-colors"
                >
                  Clear All Filters
                </button>
              </div>
            ) : (
              <p>No results available.</p>
            )}
          </div>
        ) : (
          paginatedTickets.map((ticket, idx) => (
            <InlineTicketCard key={ticket.id || idx} ticket={ticket} />
          ))
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2 px-4 py-3 bg-surface-dark border-t border-surface-lighter">
          <button
            onClick={() => setCurrentPage(1)}
            disabled={currentPage === 1}
            className="px-3 py-1.5 rounded-lg border border-surface-lighter text-slate-400 text-sm hover:bg-surface-lighter hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            «
          </button>
          <button
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
            disabled={currentPage === 1}
            className="px-3 py-1.5 rounded-lg border border-surface-lighter text-slate-400 text-sm hover:bg-surface-lighter hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            ‹
          </button>
          <span className="px-4 py-1.5 text-sm text-slate-400 font-medium">
            {currentPage} / {totalPages} Pages
          </span>
          <button
            onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
            disabled={currentPage === totalPages}
            className="px-3 py-1.5 rounded-lg border border-surface-lighter text-slate-400 text-sm hover:bg-surface-lighter hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            ›
          </button>
          <button
            onClick={() => setCurrentPage(totalPages)}
            disabled={currentPage === totalPages}
            className="px-3 py-1.5 rounded-lg border border-surface-lighter text-slate-400 text-sm hover:bg-surface-lighter hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            »
          </button>
        </div>
      )}
    </div>
  );
}
