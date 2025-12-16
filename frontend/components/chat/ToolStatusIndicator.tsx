"use client";

type Props = {
  status: string;
  isCompleted?: boolean;
};

export function ToolStatusIndicator({ status, isCompleted }: Props) {
  return (
    <div className="flex justify-start message-enter">
      <div 
        className={`max-w-[80%] md:max-w-[70%] px-4 py-3 rounded-2xl rounded-bl-md bg-surface-light border ${
          isCompleted ? "tool-completed border-green-500/30" : "tool-shimmer border-surface-lighter"
        }`}
      >
        <div className="flex items-center gap-3">
          {/* Tool icon */}
          <div className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 ${
            isCompleted ? "bg-green-500/20" : "bg-accent-500/20"
          }`}>
            {isCompleted ? (
              <svg
                className="w-3 h-3 text-green-400"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M5 13l4 4L19 7"
                />
              </svg>
            ) : (
              <svg
                className="w-3 h-3 text-accent-400"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M11.42 15.17L17.25 21A2.652 2.652 0 0021 17.25l-5.877-5.877M11.42 15.17l2.496-3.03c.317-.384.74-.626 1.208-.766M11.42 15.17l-4.655 5.653a2.548 2.548 0 11-3.586-3.586l6.837-5.63m5.108-.233c.55-.164 1.163-.188 1.743-.14a4.5 4.5 0 004.486-6.336l-3.276 3.277a3.004 3.004 0 01-2.25-2.25l3.276-3.276a4.5 4.5 0 00-6.336 4.486c.091 1.076-.071 2.264-.904 2.95l-.102.085m-1.745 1.437L5.909 7.5H4.5L2.25 3.75l1.5-1.5L7.5 4.5v1.409l4.26 4.26m-1.745 1.437l1.745-1.437m6.615 8.206L15.75 15.75M4.867 19.125h.008v.008h-.008v-.008z"
                />
              </svg>
            )}
          </div>
          {/* Status text */}
          <span className={`text-sm ${isCompleted ? "text-green-300" : "text-slate-300"}`}>
            {status}
          </span>
        </div>
      </div>
    </div>
  );
}

