"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import {
  ConversationSummary,
  deleteConversation,
  fetchHistory,
  fetchBookedTickets,
  fetchSuggestions,
  renameConversation,
  streamChatTurn,
  ensureUserId,
} from "@/lib/api";
import { useConversations } from "@/lib/useConversations";
import {
  emitConversationIdChanged,
  emitConversationDeleted,
  emitConversationRenamed,
} from "@/lib/conversationEvents";
import { logClientEvent } from "@/lib/observability";
import { resolveProviderLogoUrl } from "@/lib/logo";
import { BookedTicket, ChatMessage, TicketOption, RouteInfo } from "@/lib/state";
import type { SlotsResponse } from "@/lib/api";
import { MessageList } from "./MessageList";
import { WelcomeScreen } from "./WelcomeScreen";
import { BookedTicketsPanel } from "../BookedTicketsPanel";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function coerceString(value: unknown): string | undefined {
  if (typeof value === "string") return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return undefined;
}

function coerceNumber(value: unknown): number | undefined {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() && !Number.isNaN(Number(value))) return Number(value);
  return undefined;
}

function normalizeTicketOptions(results: unknown[]): TicketOption[] {
  return results
    .map((r, idx) => {
      if (!isRecord(r)) return null;

      const id = coerceString(r.id) ?? `ticket-${idx}`;
      const price = coerceNumber(r.price) ?? 0;
      const currency = coerceString(r.currency) ?? "EUR";

      const ticket: TicketOption = {
        id,
        price,
        currency,
        carrier: coerceString(r.carrier) ?? null,
        carrier_id: coerceString(r.carrier_id) ?? null,
        carrier_logo_url: resolveProviderLogoUrl(coerceString(r.carrier_logo_url)),
        booking_link: coerceString(r.booking_link) ?? null,
        travel_mode: coerceString(r.travel_mode) ?? null,
        provider_id: coerceString(r.provider_id) ?? null,
        schedule_type: (r.schedule_type as TicketOption["schedule_type"]) ?? null,
        departure_time: coerceString(r.departure_time),
        arrival_time: coerceString(r.arrival_time),
        duration_minutes: coerceNumber(r.duration_minutes) ?? null,
        stops: coerceNumber(r.stops) ?? null,
        metadata: isRecord(r.metadata) ? (r.metadata as Record<string, unknown>) : undefined,
      };

      return ticket;
    })
    .filter((x): x is TicketOption => Boolean(x));
}

export function ChatWindow() {
  const router = useRouter();
  const searchParams = useSearchParams();
  
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [ticketOptions, setTicketOptions] = useState<TicketOption[]>([]);
  const [showBookedTicketsPanel, setShowBookedTicketsPanel] = useState(false);
  const [bookedTickets, setBookedTickets] = useState<BookedTicket[]>([]);
  const [bookedTicketsLoading, setBookedTicketsLoading] = useState(false);
  const [bookedTicketsError, setBookedTicketsError] = useState<string | null>(null);
  const [toolStatus, setToolStatus] = useState<string | null>(null);
  const [isToolCompleted, setIsToolCompleted] = useState(false);
  const [isSearchingRoutes, setIsSearchingRoutes] = useState(false);
  const [hasDiscoveryResults, setHasDiscoveryResults] = useState(false);
  const [routeInfo, setRouteInfo] = useState<RouteInfo | undefined>(undefined);
  const [sidebarExpanded, setSidebarExpanded] = useState(false);
  const [showOfferToast, setShowOfferToast] = useState(false);
  const [editingConversationId, setEditingConversationId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");

  // Typeahead state
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const [selectedSuggestionIndex, setSelectedSuggestionIndex] = useState(-1);

  const inputRef = useRef<HTMLTextAreaElement>(null);
  const renameInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const offerToastTimeoutRef = useRef<number | null>(null);
  const debounceTimerRef = useRef<NodeJS.Timeout | null>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const userId = useRef<string>("");
  // Stream isolation: monotonic counter to identify which stream is "current"
  const streamTokenRef = useRef<number>(0);
  
  // Initialize userId on mount
  useEffect(() => {
    userId.current = ensureUserId();
  }, []);

  // Use centralized conversation management hook
  const {
    conversations,
    conversationsLoading,
    conversationsError,
    addOptimisticConversation,
    updateConversationId,
    updateConversation,
    removeConversation,
    refreshConversations,
  } = useConversations(userId.current);
  
  // Restore conversation from URL on mount
  useEffect(() => {
    const conversationIdFromUrl = searchParams.get("c");
    if (conversationIdFromUrl && conversationIdFromUrl !== conversationId) {
      // Load the conversation from URL
      openConversation(conversationIdFromUrl);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Only run on mount

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Auto-resize textarea
  useEffect(() => {
    if (inputRef.current) {
      inputRef.current.style.height = "auto";
      inputRef.current.style.height = `${Math.min(inputRef.current.scrollHeight, 150)}px`;
    }
  }, [input]);

  // Typeahead: Cleanup debounce timer on unmount
  useEffect(() => {
    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, []);

  // Typeahead: Close suggestions when input is empty
  useEffect(() => {
    if (!input.trim()) {
      setShowSuggestions(false);
      setSuggestions([]);
      setSelectedSuggestionIndex(-1);
    }
  }, [input]);

  // Typeahead: Click outside to close suggestions
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(event.target as Node)
      ) {
        setShowSuggestions(false);
      }
    };

    if (showSuggestions) {
      document.addEventListener("mousedown", handleClickOutside);
      return () => document.removeEventListener("mousedown", handleClickOutside);
    }
  }, [showSuggestions]);

  // Auto-refresh conversations when sidebar is expanded
  useEffect(() => {
    if (sidebarExpanded) {
      refreshConversations();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sidebarExpanded]);

  // Focus rename input when editing starts
  useEffect(() => {
    if (editingConversationId && renameInputRef.current) {
      renameInputRef.current.focus();
      renameInputRef.current.select();
    }
  }, [editingConversationId]);

  const startRenaming = (conversationId: string, currentTitle: string) => {
    setEditingConversationId(conversationId);
    setEditingTitle(currentTitle);
  };

  const cancelRenaming = () => {
    setEditingConversationId(null);
    setEditingTitle("");
  };

  const submitRename = async (conversationId: string) => {
    const trimmedTitle = editingTitle.trim();
    if (!trimmedTitle) {
      cancelRenaming();
      return;
    }
    try {
      await renameConversation(conversationId, trimmedTitle, userId.current);
      updateConversation(conversationId, { title: trimmedTitle });
      emitConversationRenamed(conversationId, trimmedTitle);
    } catch (err) {
      console.error(err);
      // Could show a toast here instead of alert
    }
    cancelRenaming();
  };

  const refreshBookedTickets = async () => {
    setBookedTicketsLoading(true);
    setBookedTicketsError(null);
    try {
      // For now, we hardcode a user id to match the backend dummy entries.
      const items = await fetchBookedTickets("user-123");
      setBookedTickets(items);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to load booked tickets.";
      setBookedTicketsError(message);
    } finally {
      setBookedTicketsLoading(false);
    }
  };

  // Fetch booked tickets on mount to show badge count
  useEffect(() => {
    refreshBookedTickets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Refresh booked tickets when panel opens
  useEffect(() => {
    if (!showBookedTicketsPanel) return;
    refreshBookedTickets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showBookedTicketsPanel]);

  const openConversation = async (id: string) => {
    // Abort any in-flight streaming turn before switching.
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    
    // Invalidate any pending stream events
    streamTokenRef.current += 1;
    
    setIsStreaming(false);
    setToolStatus(null);
    setIsSearchingRoutes(false);
    setIsToolCompleted(false);
    setHasDiscoveryResults(false);
    setTicketOptions([]);
    setRouteInfo(undefined);
    setShowBookedTicketsPanel(false);

    try {
      const history = await fetchHistory(id, userId.current);
      setConversationId(id);
      // Update URL to reflect active conversation
      router.replace(`/?c=${id}`);
      
      // Filter out tool messages from loaded history (they're internal only)
      const userFacingMessages = Array.isArray(history.messages) 
        ? history.messages.filter(msg => msg.role !== "tool")
        : [];
      setMessages(userFacingMessages);
      // Populate routeInfo from history slots
      const slots = history.slots;
      if (slots) {
        setRouteInfo({
          origin: slots.origin ?? undefined,
          destination: slots.destination ?? undefined,
          departureDate: slots.departure_date ?? undefined,
          returnDate: slots.return_date ?? undefined,
          adults: typeof slots.adults === "number" ? slots.adults : undefined,
          children: typeof slots.children === "number" ? slots.children : undefined,
          infants: typeof slots.infants === "number" ? slots.infants : undefined,
        });
      }
    } catch (err) {
      console.error(err);
      setMessages([
        {
          role: "assistant",
          content: "Sorry, I couldn't load that chat. Please try again.",
        },
      ]);
    }
  };

  async function handleSend(messageOverride?: string) {
    const messageToSend = messageOverride || input.trim();
    if (!messageToSend || isStreaming) return;

    const userMessage: ChatMessage = { role: "user", content: messageToSend };
    setMessages((prev) => [...prev, userMessage]);
    logClientEvent({ name: "chat_submit", data: { length: userMessage.content.length } });
    setInput("");

    // Cancel any pending typeahead API calls
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
      debounceTimerRef.current = null;
    }

    setIsStreaming(true);
    setToolStatus(null);

    // Create a new AbortController for this request
    abortControllerRef.current = new AbortController();

    // Increment stream token to invalidate any previous streams
    streamTokenRef.current += 1;
    const currentStreamToken = streamTokenRef.current;

    // Optimistic conversation creation: add placeholder immediately for new conversations
    const isNewConversation = !conversationId;
    const tempConversationId = isNewConversation ? `temp-${Date.now()}` : null;

    if (isNewConversation && tempConversationId) {
      addOptimisticConversation({
        conversation_id: tempConversationId,
        title: null, // Backend will provide title
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        message_count: 1,
      });
    }

    try {
      const newConversationId = await streamChatTurn(
        {
          conversationId,
          userId: userId.current,
          message: userMessage.content,
        },
        (event) => {
          // Ignore events from stale streams
          if (currentStreamToken !== streamTokenRef.current) {
            return;
          }
          if (event.type === "assistant_delta") {
            // Clear tool status when text starts streaming
            setToolStatus(null);
            setIsToolCompleted(false);
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "assistant") {
                next[next.length - 1] = { ...last, content: last.content + event.delta };
              } else {
                next.push({ role: "assistant", content: event.delta });
              }
              return next;
            });
          } else if (event.type === "assistant_message") {
            // Final, full content (useful to reconcile at the end)
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "assistant") {
                next[next.length - 1] = { ...last, content: event.content };
              } else {
                next.push({ role: "assistant", content: event.content });
              }
              return next;
            });
          } else if (event.type === "tool_start") {
            setToolStatus(event.message);
            setIsToolCompleted(false);
            if (event.tool_name === "discover_tickets") {
              setIsSearchingRoutes(true);
              setHasDiscoveryResults(false);
              setTicketOptions([]);
              setRouteInfo(undefined);
            }
          } else if (event.type === "tool_end") {
            // Show the tool_end message until assistant_delta arrives
            setToolStatus(event.message);
            setIsToolCompleted(true);
            if (event.tool_name === "discover_tickets") {
              setIsSearchingRoutes(false);
            }
          } else if (event.type === "ticket_results") {
            // UI consumes structured ticket results with slots from the same event
            setTicketOptions(normalizeTicketOptions(event.results));
            setHasDiscoveryResults(true);
            setIsSearchingRoutes(false);
            setToolStatus(null);

            // Use slots from the event (no need to fetch history)
            if (event.slots) {
              setRouteInfo({
                origin: event.slots.origin ?? undefined,
                destination: event.slots.destination ?? undefined,
                departureDate: event.slots.departure_date ?? undefined,
                returnDate: event.slots.return_date ?? undefined,
                adults: typeof event.slots.adults === "number" ? event.slots.adults : undefined,
                children: typeof event.slots.children === "number" ? event.slots.children : undefined,
                infants: typeof event.slots.infants === "number" ? event.slots.infants : undefined,
              });
            }
          } else if (event.type === "stream_end") {
            // Stream has logically ended - set streaming to false immediately
            // This prevents the typing indicator from flashing after content is complete
            setIsStreaming(false);
            setToolStatus(null);

            // Update conversation with backend-provided title
            const backendTitle = event.title || null;
            if (tempConversationId && event.conversation_id !== tempConversationId) {
              updateConversationId(tempConversationId, event.conversation_id, backendTitle);
              emitConversationIdChanged(tempConversationId, event.conversation_id, backendTitle ?? undefined);
            } else if (backendTitle && event.conversation_id) {
              updateConversation(event.conversation_id, { title: backendTitle });
            }
          } else if (event.type === "error") {
            setToolStatus(null);
            setIsSearchingRoutes(false);
            setMessages((prev) => [
              ...prev,
              { role: "assistant", content: `Sorry, something went wrong: ${event.message}` },
            ]);
          }

          if (event.conversation_id) {
            setConversationId((prev) => {
              const nextId = prev ?? event.conversation_id;
              // Update URL when conversation ID is first set
              if (!prev && nextId) {
                queueMicrotask(() => {
                  router.replace(`/?c=${nextId}`);
                });
              }
              return nextId;
            });
          }
        },
        abortControllerRef.current.signal,
      );
      if (!conversationId && newConversationId) {
        setConversationId(newConversationId);
        router.replace(`/?c=${newConversationId}`);
      }
    } catch (err) {
      // Don't show error message if the user intentionally aborted
      if (err instanceof Error && err.name === "AbortError") {
        // Stream was intentionally stopped by user - remove optimistic conversation
        if (tempConversationId) {
          removeConversation(tempConversationId);
        }
        return;
      }
      setToolStatus(null);
      setIsSearchingRoutes(false);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Sorry, something went wrong while contacting the server.",
        },
      ]);
      // Remove optimistic conversation on error
      if (tempConversationId) {
        removeConversation(tempConversationId);
      }
      console.error(err);
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
    }
  }

  function handleStop() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsStreaming(false);
    setToolStatus(null);
    setIsSearchingRoutes(false);
  }

  const handleSuggestionClick = (suggestion: string) => {
    handleSend(suggestion);
  };

  // Typeahead handlers
  const fetchSuggestionsDebounced = useCallback((text: string) => {
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    if (!text.trim()) {
      setSuggestions([]);
      setShowSuggestions(false);
      return;
    }

    setLoadingSuggestions(true);

    debounceTimerRef.current = setTimeout(async () => {
      try {
        const results = await fetchSuggestions(text);
        setSuggestions(results);
        setShowSuggestions(results.length > 0);
        setSelectedSuggestionIndex(-1);
      } catch (error) {
        console.error("Suggestion fetch error:", error);
        setSuggestions([]);
        setShowSuggestions(false);
      } finally {
        setLoadingSuggestions(false);
      }
    }, 500);
  }, []);

  const handleSuggestionSelect = useCallback((suggestion: string) => {
    setInput(suggestion);
    setShowSuggestions(false);
    setSuggestions([]);
    setSelectedSuggestionIndex(-1);
    inputRef.current?.focus();
  }, []);

  const showNotificationsToast = () => {
    if (offerToastTimeoutRef.current) {
      window.clearTimeout(offerToastTimeoutRef.current);
      offerToastTimeoutRef.current = null;
    }
    setShowOfferToast(true);
    offerToastTimeoutRef.current = window.setTimeout(() => {
      setShowOfferToast(false);
      offerToastTimeoutRef.current = null;
    }, 4500);
  };

  const handleNewChat = () => {
    // Abort any in-flight streaming turn
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    
    // Invalidate any pending stream events
    streamTokenRef.current += 1;
    
    setMessages([]);
    setConversationId(undefined);
    setTicketOptions([]);
    setHasDiscoveryResults(false);
    setRouteInfo(undefined);
    setShowBookedTicketsPanel(false);
    setIsStreaming(false);
    setToolStatus(null);
    setIsSearchingRoutes(false);
    setIsToolCompleted(false);
    
    // Clear URL query param
    router.replace("/");
  };

  const hasMessages = messages.length > 0;

  const injectTicketContext = (ticket: BookedTicket, intent: "ask" | "manage") => {
    const context = [
      "Booked ticket context:",
      `- Booking reference: ${ticket.booking_reference}`,
      `- Status: ${ticket.status}`,
      `- Route: ${ticket.origin} -> ${ticket.destination}`,
      `- Mode: ${ticket.travel_mode}${ticket.carrier ? ` (${ticket.carrier})` : ""}`,
      `- Departure: ${ticket.departure_time}`,
      `- Arrival: ${ticket.arrival_time}`,
      `- Price: ${ticket.currency} ${ticket.price}`,
      "",
      intent === "manage"
        ? "Help me manage this booking (changes/cancellation/refund rules/check-in/seat selection)."
        : "I have a question about this booking:",
    ].join("\n");

    setInput(context);
    setShowBookedTicketsPanel(false);
    // Focus input on next tick so the textarea exists and value is set.
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  return (
    <div className="flex h-full">
      {/* Left Sidebar */}
      <aside
        className={`flex-shrink-0 flex flex-col bg-surface-dark border-r border-surface-lighter transition-all duration-200 ${
          sidebarExpanded ? "w-56" : "w-16"
        }`}
      >
        {/* Top section */}
        <div className="flex flex-col gap-1 p-2">
          {/* Toggle button */}
          <button
            onClick={() => setSidebarExpanded(!sidebarExpanded)}
            className="w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
            aria-label="Toggle sidebar"
          >
            <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
            </svg>
            {sidebarExpanded && <span className="text-sm font-medium truncate">Menu</span>}
          </button>

          {/* New Chat */}
          <button
            onClick={handleNewChat}
            className="w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
            aria-label="New chat"
          >
            <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            {sidebarExpanded && <span className="text-sm truncate">New Chat</span>}
          </button>

          {/* Search Chat */}
          <button
            className="w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
            aria-label="Search chats"
          >
            <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
            </svg>
            {sidebarExpanded && <span className="text-sm truncate">Search</span>}
          </button>

          {/* Booked Tickets */}
          <button
            onClick={() => setShowBookedTicketsPanel((v) => !v)}
            className="relative w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
            aria-label="Booked tickets"
          >
            <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16.5 6v.75m0 3v.75m0 3v.75m0 3V18m-9-5.25h5.25M7.5 15h3M3.375 5.25c-.621 0-1.125.504-1.125 1.125v3.026a2.999 2.999 0 0 1 0 5.198v3.026c0 .621.504 1.125 1.125 1.125h17.25c.621 0 1.125-.504 1.125-1.125v-3.026a2.999 2.999 0 0 1 0-5.198V6.375c0-.621-.504-1.125-1.125-1.125H3.375Z" />
            </svg>
            {sidebarExpanded && <span className="text-sm truncate">Tickets</span>}
            {bookedTickets.length > 0 && (
              <span className={`${sidebarExpanded ? "ml-auto" : "absolute -top-1 -right-1"} w-5 h-5 rounded-full bg-accent-500 text-white text-xs flex items-center justify-center font-medium`}>
                {bookedTickets.length}
              </span>
            )}
          </button>
        </div>

        {/* Chats list - only visible when sidebar is expanded */}
        {sidebarExpanded ? (
          <div className="flex-1 overflow-y-auto px-2 pb-2">
            <div className="px-3 pt-2 pb-1">
              <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
                Chats
              </div>
            </div>
            <div className="h-px bg-surface-lighter/80 mx-3 mb-2" />

            {conversationsLoading ? (
              <div className="px-3 py-2 text-xs text-slate-500">Loading…</div>
            ) : conversationsError ? (
              <div className="px-3 py-2 text-xs text-red-400">
                {conversationsError}
              </div>
            ) : conversations.length === 0 ? (
              <div className="px-3 py-2 text-xs text-slate-500">
                No chats yet.
              </div>
            ) : (
              <div className="space-y-1">
                {conversations.map((c) => {
                  const title = (c.title || "Untitled chat").trim();
                  const isActive = c.conversation_id === conversationId;
                  const isEditing = editingConversationId === c.conversation_id;
                  return (
                    <div
                      key={c.conversation_id}
                      className={`group w-full rounded-lg conversation-fade-in ${
                        c.isHighlighted ? "conversation-highlight" : ""
                      } ${
                        isActive ? "bg-surface-light" : "hover:bg-surface-light"
                      }`}
                    >
                      <div className="w-full h-10 flex items-center gap-2 px-3">
                        {isEditing ? (
                          <input
                            ref={renameInputRef}
                            type="text"
                            className="flex-1 h-7 px-2 text-sm bg-surface-darker border border-accent-500 rounded text-white outline-none"
                            value={editingTitle}
                            onChange={(e) => setEditingTitle(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter") {
                                e.preventDefault();
                                submitRename(c.conversation_id);
                              } else if (e.key === "Escape") {
                                cancelRenaming();
                              }
                            }}
                            onBlur={() => submitRename(c.conversation_id)}
                          />
                        ) : (
                          <button
                            onClick={() => openConversation(c.conversation_id)}
                            className="min-w-0 flex-1 h-10 text-left"
                            aria-label={`Open chat ${title}`}
                            disabled={isStreaming}
                            title={title}
                          >
                            <div
                              className={`text-sm truncate ${
                                isActive ? "text-white" : "text-slate-200"
                              }`}
                            >
                              {title}
                            </div>
                          </button>
                        )}

                        {!isEditing && (
                          <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                            <button
                              type="button"
                              className="w-8 h-8 rounded-md hover:bg-surface-lighter flex items-center justify-center text-slate-400 hover:text-white"
                              aria-label="Rename chat"
                              onClick={() => startRenaming(c.conversation_id, title)}
                            >
                              <svg
                                className="w-4 h-4"
                                fill="none"
                                viewBox="0 0 24 24"
                                stroke="currentColor"
                              >
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={1.5}
                                  d="M16.862 3.487a2.25 2.25 0 0 1 3.182 3.182L8.25 18.463 3 21l2.537-5.25L16.862 3.487Z"
                                />
                              </svg>
                            </button>
                            <button
                            type="button"
                            className="w-8 h-8 rounded-md hover:bg-surface-lighter flex items-center justify-center text-slate-400 hover:text-white"
                            aria-label="Delete chat"
                            onClick={async () => {
                              const ok = window.confirm(
                                "Delete this chat? This cannot be undone.",
                              );
                              if (!ok) return;
                              try {
                                await deleteConversation(c.conversation_id, userId.current);
                                removeConversation(c.conversation_id);
                                emitConversationDeleted(c.conversation_id);
                                if (conversationId === c.conversation_id) {
                                  handleNewChat();
                                }
                              } catch (err) {
                                console.error(err);
                                alert("Failed to delete chat.");
                              }
                            }}
                          >
                            <svg
                              className="w-4 h-4"
                              fill="none"
                              viewBox="0 0 24 24"
                              stroke="currentColor"
                            >
                              <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={1.5}
                                d="M6 7.5h12m-10.5 0 .75 12A2.25 2.25 0 0 0 10.494 21h3.012a2.25 2.25 0 0 0 2.244-1.5l.75-12M9.75 7.5V6a1.5 1.5 0 0 1 1.5-1.5h1.5A1.5 1.5 0 0 1 14.25 6v1.5"
                              />
                            </svg>
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ) : (
          <div className="flex-1" />
        )}

        {/* Bottom section - User */}
        <div className="p-2 border-t border-surface-lighter">
          <button
            className="w-full h-10 rounded-lg hover:bg-surface-light flex items-center gap-3 px-3 transition-colors text-slate-400 hover:text-white"
            aria-label="User profile"
          >
            <div className="w-5 h-5 rounded-full bg-surface-lighter flex items-center justify-center flex-shrink-0">
              <svg className="w-3 h-3 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
              </svg>
            </div>
            {sidebarExpanded && <span className="text-sm truncate">Guest</span>}
          </button>
        </div>
      </aside>

      {/* Main chat area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Sticky header - appears when conversation starts */}
        {hasMessages && (
          <div className="sticky top-0 z-10 px-6 py-3">
            <h2 className="text-xl font-black text-white tracking-tight font-brand">omio.ai</h2>
          </div>
        )}

        {/* Messages area */}
        <div className="flex-1 overflow-y-auto">
          {hasMessages ? (
            <div className="max-w-3xl mx-auto px-4 py-6">
              <MessageList
                messages={messages}
                isStreaming={isStreaming}
                toolStatus={toolStatus}
                isToolCompleted={isToolCompleted}
                ticketOptions={ticketOptions}
                routeInfo={routeInfo}
                isSearchingRoutes={isSearchingRoutes}
                hasDiscoveryResults={hasDiscoveryResults}
              />
              <div ref={messagesEndRef} />
            </div>
          ) : (
            <WelcomeScreen onSuggestionClick={handleSuggestionClick} />
          )}
        </div>

        {/* Input area */}
        <div className="flex-shrink-0 pb-4">
          <div className="max-w-3xl mx-auto px-4">
            <div className="flex gap-3 items-end">
              <div className="relative flex-1">
                <textarea
                  ref={inputRef}
                  className="w-full min-h-[48px] px-4 py-3 leading-6 rounded-xl bg-surface-light ring-1 ring-surface-lighter text-white placeholder-slate-400 resize-none outline-none focus:ring-accent-500/50 input-glow transition-all"
                  placeholder="Ask about routes, dates, or booking details..."
                  value={input}
                  onChange={(e) => {
                    const newValue = e.target.value;
                    setInput(newValue);
                    fetchSuggestionsDebounced(newValue);
                  }}
                  onKeyDown={(e) => {
                    // Handle suggestion navigation
                    if (showSuggestions && suggestions.length > 0) {
                      if (e.key === "ArrowDown") {
                        e.preventDefault();
                        setSelectedSuggestionIndex((prev) =>
                          prev < suggestions.length - 1 ? prev + 1 : prev
                        );
                        return;
                      }
                      if (e.key === "ArrowUp") {
                        e.preventDefault();
                        setSelectedSuggestionIndex((prev) => (prev > 0 ? prev - 1 : -1));
                        return;
                      }
                      if (e.key === "Enter" && selectedSuggestionIndex >= 0) {
                        e.preventDefault();
                        handleSuggestionSelect(suggestions[selectedSuggestionIndex]);
                        return;
                      }
                      if (e.key === "Escape") {
                        e.preventDefault();
                        setShowSuggestions(false);
                        return;
                      }
                    }

                    // Existing send logic
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSend();
                    }
                  }}
                  rows={1}
                  disabled={isStreaming}
                />

                {/* Suggestions Dropdown */}
                {showSuggestions && (
                  <div
                    ref={dropdownRef}
                    className="absolute bottom-full left-0 right-0 mb-1 max-h-60 overflow-y-auto rounded-lg border border-gray-700 bg-gray-800 shadow-lg z-50"
                  >
                    {loadingSuggestions ? (
                      <div className="px-4 py-3 text-sm text-gray-400">
                        Loading suggestions...
                      </div>
                    ) : suggestions.length > 0 ? (
                      <ul className="py-1">
                        {suggestions.map((suggestion, index) => (
                          <li
                            key={index}
                            className={`
                              cursor-pointer px-4 py-2 text-sm transition-colors
                              ${
                                index === selectedSuggestionIndex
                                  ? "bg-gray-700 text-white"
                                  : "text-gray-300 hover:bg-gray-700 hover:text-white"
                              }
                            `}
                            onClick={() => handleSuggestionSelect(suggestion)}
                            onMouseEnter={() => setSelectedSuggestionIndex(index)}
                          >
                            {suggestion}
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                )}
              </div>
              {isStreaming ? (
                <button
                  className="send-btn flex-shrink-0 w-12 h-12 rounded-full bg-accent-500 hover:bg-accent-600 text-white flex items-center justify-center streaming-pulse"
                  onClick={handleStop}
                  aria-label="Stop generating"
                >
                  {/* Stop icon (square) */}
                  <svg
                    className="w-4 h-4"
                    fill="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <rect x="6" y="6" width="12" height="12" rx="2" />
                  </svg>
                </button>
              ) : (
                <button
                  className="send-btn flex-shrink-0 w-12 h-12 rounded-full bg-accent-500 hover:bg-accent-600 text-white flex items-center justify-center disabled:opacity-50 disabled:cursor-not-allowed"
                  onClick={() => handleSend()}
                  disabled={!input.trim()}
                  aria-label="Send message"
                >
                  {/* Paper plane icon */}
                  <svg
                    className="w-5 h-5"
                    fill="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
                  </svg>
                </button>
              )}
            </div>
            {/* Disclaimer */}
            <div className="mt-2 text-center">
              <p className="text-xs text-slate-500">
                omio.ai can make mistakes. Please double-check responses.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Top-right Notifications button (offers) */}
      <button
        type="button"
        onClick={showNotificationsToast}
        className="relative fixed top-4 right-4 z-40 w-11 h-11 rounded-full bg-surface-light hover:bg-surface-lighter ring-1 ring-surface-lighter text-slate-200 flex items-center justify-center transition-colors"
        aria-label="Notifications"
        title="Notifications"
      >
        <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M14.857 17.082a23.848 23.848 0 0 1-5.714 0A5.002 5.002 0 0 0 8 21h8a5.002 5.002 0 0 0-1.143-3.918ZM18 8a6 6 0 1 0-12 0c0 7-3 7-3 7h18s-3 0-3-7Z"
          />
        </svg>
        {/* Notification badge */}
        <span className="absolute -top-1 -right-1 w-5 h-5 rounded-full bg-accent-500 text-white text-xs flex items-center justify-center font-medium">
          2
        </span>
      </button>

      {/* Notifications toast */}
      {showOfferToast && (
        <div className="fixed top-16 right-4 z-50 w-[360px] rounded-xl bg-surface-dark/95 backdrop-blur-sm ring-1 ring-surface-lighter shadow-2xl">
          {/* Header with close button */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-surface-lighter">
            <div className="text-sm font-semibold text-white">Notifications (2)</div>
            <button
              onClick={() => setShowOfferToast(false)}
              className="w-6 h-6 rounded-md hover:bg-surface-lighter flex items-center justify-center transition-colors"
              aria-label="Close notifications"
            >
              <svg className="w-4 h-4 text-slate-400 hover:text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
          {/* Notification items */}
          <div className="p-3 space-y-2">
            {/* Notification 1 */}
            <div className="rounded-lg bg-surface-light/50 px-3 py-2.5 hover:bg-surface-light transition-colors">
              <div className="text-sm font-medium text-white">Exciting offers on your way</div>
              <div className="text-xs text-slate-400 mt-1">
                Special discounts available for your upcoming trips
              </div>
            </div>
            {/* Notification 2 */}
            <div className="rounded-lg bg-surface-light/50 px-3 py-2.5 hover:bg-surface-light transition-colors">
              <div className="text-sm font-medium text-white">Price drop alert</div>
              <div className="text-xs text-slate-400 mt-1">
                The price for train from berlin to london dropped by 10%
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Booked tickets overlay drawer */}
      {showBookedTicketsPanel && (
        <BookedTicketsPanel
          tickets={bookedTickets}
          isLoading={bookedTicketsLoading}
          error={bookedTicketsError}
          onClose={() => setShowBookedTicketsPanel(false)}
          onAsk={(t) => injectTicketContext(t, "ask")}
          onManage={(t) => injectTicketContext(t, "manage")}
        />
      )}
    </div>
  );
}
