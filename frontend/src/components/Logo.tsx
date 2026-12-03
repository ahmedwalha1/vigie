/** Vigie mark: the favicon's maroon tile with a two-tone flame, drawn inline so it stays sharp at any size. */
export function Logo({ size = 40 }: { size?: number }) {
  return (
    <svg className="logo-mark" width={size} height={size} viewBox="0 0 32 32" aria-hidden>
      <rect width="32" height="32" rx="9" fill="#551530" />
      <path fill="#ff7a35" d="M16 4.5c1.4 4.4 6.6 7 6.6 13.6a6.6 6.6 0 0 1-13.2 0c0-3.4 1.9-5.5 3.4-7.6.4 2 1.4 3 2.6 3.5-.8-3.4-.6-6.6.6-9.5z" />
      <path fill="#ffc94a" d="M16 15.8c1.2 2 3 3.1 3 5.4a3 3 0 0 1-6 0c0-1.8 1.6-3 3-5.4z" />
    </svg>
  )
}
