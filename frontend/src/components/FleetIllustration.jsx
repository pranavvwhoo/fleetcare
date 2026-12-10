export default function FleetIllustration({ className = '' }) {
  return (
    <svg
      aria-hidden="true"
      className={`fleet-illustration ${className}`}
      fill="none"
      viewBox="0 0 620 390"
      xmlns="http://www.w3.org/2000/svg"
    >
      <circle className="art-orbit" cx="430" cy="176" r="139" />
      <circle className="art-orbit art-orbit-inner" cx="430" cy="176" r="105" />
      <circle className="art-sun" cx="489" cy="92" r="30" />
      <path className="art-cloud" d="M392 74c10-20 41-14 44 8h19" />
      <path className="art-ground" d="M59 290h514" />
      <path className="art-road" d="M70 320h500" />
      <path className="art-road-line" d="M103 320h86m27 0h86m27 0h86m27 0h86" />
      <g className="art-tool art-tool-wrench">
        <path d="m486 174 22-22a24 24 0 0 1-31 31l-46 46a14 14 0 0 1-20-20l46-46a24 24 0 0 1 29-31l-22 22 22 20Z" />
        <circle cx="444" cy="219" r="5" />
      </g>
      <g className="art-tire" transform="translate(466 250)">
        <circle r="39" />
        <circle r="25" />
        <circle r="8" />
        <path d="M0-25v-14M18-18l10-10M25 0h14M18 18l10 10M0 25v14M-18 18l-10 10M-25 0h-14M-18-18l-10-10" />
      </g>
      <g className="art-truck">
        <path className="art-truck-shadow" d="M82 285h300l-25 14H104z" />
        <path className="art-truck-body" d="M111 171h190a15 15 0 0 1 15 15v81H96v-81a15 15 0 0 1 15-15Z" />
        <path className="art-truck-cab" d="M316 201h80l48 46v20H316z" />
        <path className="art-truck-window" d="M331 214h54l33 33h-87z" />
        <path className="art-truck-detail" d="M112 190h183M128 205v42M277 205v42M96 267h348" />
        <path className="art-truck-accent" d="M96 252h220v15H96z" />
        <path className="art-truck-logo" d="M153 224h70" />
        <path className="art-truck-logo art-truck-logo-short" d="M153 236h44" />
        <circle className="art-wheel-outer" cx="158" cy="270" r="25" />
        <circle className="art-wheel-inner" cx="158" cy="270" r="11" />
        <circle className="art-wheel-outer" cx="373" cy="270" r="25" />
        <circle className="art-wheel-inner" cx="373" cy="270" r="11" />
        <path className="art-light" d="M425 252h17v10h-17z" />
      </g>
      <g className="art-spark art-spark-one">
        <path d="M104 117v18M95 126h18" />
      </g>
      <g className="art-spark art-spark-two">
        <path d="M533 138v13M526.5 144.5h13" />
      </g>
      <circle className="art-dot" cx="354" cy="101" r="4" />
      <circle className="art-dot art-dot-two" cx="510" cy="215" r="3" />
    </svg>
  )
}
