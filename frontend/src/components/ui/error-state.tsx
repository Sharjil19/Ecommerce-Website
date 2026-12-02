interface ErrorStateProps {
  title?: string;
  message: string;
}

export function ErrorState({
  message,
  title = "Something went wrong",
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4"
    >
      <h2 className="font-semibold text-red-900">{title}</h2>
      <p className="mt-1 text-sm leading-6 text-red-800">{message}</p>
    </div>
  );
}
