import { LoaderCircle } from "lucide-react";

export default function Spinner({ size = "md", className = "" }) {
  const sizes = { sm: "h-4 w-4", md: "h-5 w-5", lg: "h-7 w-7" };

  return (
    <LoaderCircle
      aria-hidden="true"
      className={`animate-spin text-brand-600 ${sizes[size]} ${className}`}
    />
  );
}
