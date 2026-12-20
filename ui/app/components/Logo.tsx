export default function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 32 32" fill="none" aria-hidden>
        <path
          d="M6 28V14a10 10 0 0 1 20 0v14"
          stroke="#818cf8"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <rect x="11" y="13" width="6" height="2.6" rx="1.3" fill="#f87171" />
        <rect x="11" y="18.5" width="10" height="2.6" rx="1.3" fill="#4ade80" />
      </svg>
      <span className="logo-word">diffgate</span>
    </span>
  );
}