export function TypingDots() {
  return (
    <span className="flex h-6 items-center gap-1" aria-hidden="true">
      {["0ms", "150ms", "300ms"].map((animationDelay) => (
        <span
          key={animationDelay}
          className="size-1.5 rounded-full bg-current opacity-60 motion-safe:animate-bounce"
          style={{ animationDelay }}
        />
      ))}
    </span>
  );
}
