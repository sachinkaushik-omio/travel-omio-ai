export default function NotFound() {
  return (
    <div className="h-screen flex flex-col items-center justify-center bg-surface-dark text-white">
      <h1 className="text-4xl font-bold mb-4">404</h1>
      <p className="text-slate-400 mb-6">Page not found</p>
      <a
        href="/"
        className="px-4 py-2 bg-accent-500 hover:bg-accent-600 rounded-lg transition-colors"
      >
        Go home
      </a>
    </div>
  );
}
