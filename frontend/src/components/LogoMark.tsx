export default function LogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth="3.4"
      strokeLinecap="round"
    >
      <path d="M4 15v8M10 7v18M16 14v5M22 7v18" />
      <path d="M28 15v8" stroke="var(--accent)" />
    </svg>
  );
}
