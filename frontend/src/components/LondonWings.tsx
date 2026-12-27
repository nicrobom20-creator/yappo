// Solid enamel facets keep the same contrast at passport and lapel sizes.
function Wing() {
  return <>
    <path d="M43 14 5 7Q1 6 3 12Q5 21 13 24L10 24Q8 24 10 28Q13 35 21 37L18 37Q16 37 19 41Q25 49 43 48Z"
      fill="#b46a1f" stroke="#142342" strokeWidth="3" />
    <path d="M43 16 5 9Q8 20 19 22L43 27Z" fill="#ffce55" />
    <path d="M43 16 5 9 9 14 43 20Z" fill="#fff3ac" />
    <path d="M42 29 12 25Q15 33 26 34L42 36Z" fill="#ffc34c" />
    <path d="M42 29 12 25 15 29 42 32Z" fill="#ffe893" />
    <path d="M43 39 21 38Q25 45 43 45Z" fill="#ffbb3c" />
    <path d="M43 39 21 38 25 41 43 42Z" fill="#ffdf77" />
  </>;
}

export function LondonWings({ className }: { className?: string }) {
  return <svg viewBox="0 0 120 60" className={className} aria-hidden="true" focusable="false"
    fill="none" stroke="none" strokeLinejoin="round" strokeLinecap="round">
    <Wing />
    <g transform="translate(120 0) scale(-1 1)"><Wing /></g>
    <circle cx="60" cy="30" r="27" fill="#bc7126" stroke="#142342" strokeWidth="3" />
    <circle cx="60" cy="28.5" r="25" fill="#ffcf59" />
    <path d="M37 27A23 23 0 0 1 72 9" stroke="#fff4b1" strokeWidth="3" />
    <circle cx="60" cy="30" r="21.5" fill="#152954" />
    <path d="M40 30A20 20 0 0 1 74 16Q62 14 53 24L41 36Z" fill="#28477c" />
    <path d="M46 23 47 26 50 27 47 28 46 31 45 28 42 27 45 26ZM73 31 74 34 77 35 74 36 73 39 72 36 69 35 72 34Z" fill="#fff1ab" />
    {/* Elizabeth Tower, a red enamel spire and a legible clock at small sizes. */}
    <path d="M53 25H67V45H69V47Q60 51 51 47V45H53Z" fill="#ffc44b" />
    <path d="M55 38V45M60 38V46M65 38V45" stroke="#975020" strokeWidth="2" />
    <path d="M52 24 57 17 60 11 63 17 68 24Z" fill="#ff424b" />
    <path d="M60 11 60 23H53L57 17Z" fill="#ff7966" />
    <path d="M51 24H69" stroke="#ffdf7b" strokeWidth="2.5" />
    <circle cx="60" cy="31" r="6.4" fill="#fff9db" stroke="#603620" strokeWidth="1.5" />
    <path d="M60 27V31L63 32.5" stroke="#142342" strokeWidth="2" />
  </svg>;
}

export function LondonWingsPin() {
  return <svg x="-43" y="21" width="82" height="41" data-piece="pin-london-trip" focusable="false">
    <LondonWings />
  </svg>;
}
