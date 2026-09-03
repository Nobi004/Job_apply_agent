export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold gradient-text">CareerOS</h1>
          <p className="text-white/50 text-sm mt-2">AI Career Agent</p>
        </div>

        {/* Auth Card */}
        <div className="glass p-8">{children}</div>

        {/* Footer */}
        <p className="text-center text-white/30 text-xs mt-6">
          Powered by AI. Built for your career.
        </p>
      </div>
    </div>
  );
}
