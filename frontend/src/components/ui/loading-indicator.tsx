interface LoadingIndicatorProps {
  label?: string;
}

export function LoadingIndicator({
  label = "Loading",
}: LoadingIndicatorProps) {
  return (
    <div role="status" className="inline-flex items-center gap-3 text-sm text-muted">
      <span
        aria-hidden="true"
        className="h-5 w-5 animate-spin rounded-full border-2 border-brand/20 border-t-brand motion-reduce:animate-none"
      />
      <span>{label}</span>
    </div>
  );
}
