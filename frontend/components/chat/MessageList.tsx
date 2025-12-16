"use client";

import { ChatMessage, TicketOption, RouteInfo } from "@/lib/state";
import { MessageBubble } from "./MessageBubble";
import { ToolStatusIndicator } from "./ToolStatusIndicator";
import { TypingIndicator } from "./TypingIndicator";
import { InlineTicketResults } from "./InlineTicketResults";

type Props = {
  messages: ChatMessage[];
  isStreaming?: boolean;
  toolStatus?: string | null;
  isToolCompleted?: boolean;
  ticketOptions?: TicketOption[];
  routeInfo?: RouteInfo;
  isSearchingRoutes?: boolean;
  hasDiscoveryResults?: boolean;
};

export function MessageList({ 
  messages, 
  isStreaming, 
  toolStatus, 
  isToolCompleted,
  ticketOptions = [],
  routeInfo,
  isSearchingRoutes = false,
  hasDiscoveryResults = false,
}: Props) {
  // Show inline results when:
  // 1. Tool has completed (isToolCompleted) and we have results, OR
  // 2. We have discovery results to show
  const showInlineResults = (isToolCompleted && ticketOptions.length > 0) || hasDiscoveryResults;
  const showLoadingState = isSearchingRoutes && ticketOptions.length === 0;

  // Check if we already have assistant content (to avoid showing typing indicator after stream completes)
  const lastMessage = messages[messages.length - 1];
  const hasAssistantContent = lastMessage?.role === "assistant" && lastMessage?.content;

  // Find the index where we should insert results (after last user message before assistant response)
  const lastUserIdx = messages.map((m, i) => ({ msg: m, idx: i }))
    .filter(item => item.msg.role === "user")
    .pop()?.idx ?? -1;

  return (
    <div className="flex flex-col gap-4">
      {messages
        .filter(msg => msg.role !== "tool") // Hide internal tool messages from UI
        .map((msg, idx) => {
          // Find original index for result positioning
          const originalIdx = messages.indexOf(msg);
          
          return (
            <div key={`${msg.role}-${idx}`}>
              <MessageBubble message={msg} />
              
              {/* Show results immediately after user message when tool completes */}
              {originalIdx === lastUserIdx && (showInlineResults || showLoadingState) && (
                <InlineTicketResults 
                  tickets={ticketOptions} 
                  routeInfo={routeInfo}
                  isLoading={showLoadingState}
                />
              )}
            </div>
          );
        })}
      
      {/* Tool status indicator - shows during and after tool execution */}
      {toolStatus && (
        <ToolStatusIndicator status={toolStatus} isCompleted={isToolCompleted} />
      )}
      
      {/* Typing indicator - only show when streaming AND no assistant content yet */}
      {isStreaming && !toolStatus && !hasAssistantContent && <TypingIndicator />}
    </div>
  );
}
