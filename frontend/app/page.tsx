import { Suspense } from "react";
import { ChatWindow } from "@/components/chat/ChatWindow";

function ChatWindowFallback() {
  return (
    <div className="flex-1 flex items-center justify-center">
      <div className="text-slate-400">Loading...</div>
    </div>
  );
}

export default function Home() {
  return (
    <main className="h-screen flex flex-col">
      <Suspense fallback={<ChatWindowFallback />}>
        <ChatWindow />
      </Suspense>
    </main>
  );
}
