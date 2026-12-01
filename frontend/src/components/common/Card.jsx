export default function Card({
  children,
  className = "",
  padding = "p-5 sm:p-6",
  as: Component = "div",
  ...props
}) {
  return (
    <Component
      className={`surface-card ${padding} ${className}`}
      {...props}
    >
      {children}
    </Component>
  );
}
