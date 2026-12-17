import type { CSSProperties } from 'react'

interface CircuitTrace {
  id: string
  d: string
  nodeX: number
  nodeY: number
  duration: string
  delay: string
  radius: number
}

// 45-degree PCB circuit traces radiating from the central AI Brain IQ microchip
const CIRCUIT_TRACES: CircuitTrace[] = [
  // Left side traces
  { id: 'l1', d: 'M 196 176 L 154 176 L 118 140 L 52 140', nodeX: 52, nodeY: 140, duration: '3.1s', delay: '0s', radius: 3.8 },
  { id: 'l2', d: 'M 196 196 L 142 196 L 112 166 L 38 166', nodeX: 38, nodeY: 166, duration: '3.6s', delay: '0.5s', radius: 4.5 },
  { id: 'l3', d: 'M 196 216 L 128 216 L 106 194 L 68 194', nodeX: 68, nodeY: 194, duration: '2.9s', delay: '1.1s', radius: 3.4 },
  { id: 'l4', d: 'M 196 236 L 108 236 L 84 260 L 34 260', nodeX: 34, nodeY: 260, duration: '3.4s', delay: '0.3s', radius: 4.6 },
  { id: 'l5', d: 'M 196 256 L 140 256 L 102 294 L 54 294', nodeX: 54, nodeY: 294, duration: '4.0s', delay: '1.4s', radius: 4.0 },
  { id: 'l6', d: 'M 196 276 L 158 276 L 116 318 L 76 318', nodeX: 76, nodeY: 318, duration: '3.3s', delay: '0.8s', radius: 3.6 },

  // Right side traces
  { id: 'r1', d: 'M 404 176 L 446 176 L 482 140 L 548 140', nodeX: 548, nodeY: 140, duration: '3.2s', delay: '0.2s', radius: 3.8 },
  { id: 'r2', d: 'M 404 196 L 458 196 L 488 166 L 562 166', nodeX: 562, nodeY: 166, duration: '2.8s', delay: '0.7s', radius: 4.5 },
  { id: 'r3', d: 'M 404 216 L 472 216 L 494 194 L 532 194', nodeX: 532, nodeY: 194, duration: '3.7s', delay: '1.3s', radius: 3.4 },
  { id: 'r4', d: 'M 404 236 L 492 236 L 516 260 L 566 260', nodeX: 566, nodeY: 260, duration: '3.0s', delay: '0.4s', radius: 4.6 },
  { id: 'r5', d: 'M 404 256 L 460 256 L 498 294 L 546 294', nodeX: 546, nodeY: 294, duration: '3.9s', delay: '1.0s', radius: 4.0 },
  { id: 'r6', d: 'M 404 276 L 442 276 L 484 318 L 524 318', nodeX: 524, nodeY: 318, duration: '3.3s', delay: '1.6s', radius: 3.6 },

  // Top chip pins radiating upward
  { id: 't1', d: 'M 244 132 L 244 96 L 214 66 L 178 66', nodeX: 178, nodeY: 66, duration: '3.5s', delay: '0.6s', radius: 3.4 },
  { id: 't2', d: 'M 268 132 L 268 88 L 248 68', nodeX: 248, nodeY: 68, duration: '3.1s', delay: '1.2s', radius: 3.2 },
  { id: 't3', d: 'M 332 132 L 332 88 L 352 68', nodeX: 352, nodeY: 68, duration: '3.2s', delay: '0.9s', radius: 3.2 },
  { id: 't4', d: 'M 356 132 L 356 96 L 386 66 L 422 66', nodeX: 422, nodeY: 66, duration: '3.6s', delay: '0.3s', radius: 3.4 },

  // Bottom chip pins radiating downward into the open area below P
  { id: 'b1', d: 'M 244 328 L 244 360 L 212 392 L 166 392', nodeX: 166, nodeY: 392, duration: '3.4s', delay: '0.4s', radius: 3.6 },
  { id: 'b2', d: 'M 270 328 L 270 374 L 248 396', nodeX: 248, nodeY: 396, duration: '2.9s', delay: '1.0s', radius: 3.4 },
  { id: 'b3', d: 'M 300 328 L 300 388', nodeX: 300, nodeY: 388, duration: '3.2s', delay: '0.1s', radius: 4.0 },
  { id: 'b4', d: 'M 330 328 L 330 374 L 352 396', nodeX: 352, nodeY: 396, duration: '3.0s', delay: '1.4s', radius: 3.4 },
  { id: 'b5', d: 'M 356 328 L 356 360 L 388 392 L 434 392', nodeX: 434, nodeY: 392, duration: '3.5s', delay: '0.7s', radius: 3.6 },
]

// Microchip pins along all 4 sides of the 208x196 chip frame (x: 196..404, y: 132..328)
const CHIP_PINS_TOP = [224, 244, 268, 300, 332, 356, 376]
const CHIP_PINS_SIDE = [156, 176, 196, 216, 236, 256, 276, 296]

interface FloatingDocIcon {
  x: number
  y: number
  kind: 'pdf' | 'file'
  scale: number
  duration: string
  delay: string
}

const FLOATING_DOC_ICONS: FloatingDocIcon[] = [
  { x: 288, y: 58, kind: 'pdf', scale: 0.9, duration: '4.2s', delay: '0s' },
  { x: 420, y: 100, kind: 'file', scale: 0.94, duration: '4.6s', delay: '0.8s' },
  { x: 418, y: 312, kind: 'pdf', scale: 0.94, duration: '4.0s', delay: '0.4s' },
  { x: 158, y: 308, kind: 'file', scale: 0.88, duration: '4.8s', delay: '1.3s' },
  { x: 158, y: 98, kind: 'pdf', scale: 0.85, duration: '4.4s', delay: '1.7s' },
]

export function NeuralBrainBackground() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden select-none">
      {/* Ambient radial golden aura behind the Microchip & P mark */}
      <div
        className="absolute left-1/2 top-1/2 h-80 w-80 -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(244,217,160,0.32) 0%, rgba(200,121,44,0.22) 48%, rgba(91,70,50,0) 75%)',
        }}
      />
      <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-[#C8792C]/25 blur-3xl" />
      <div className="absolute -bottom-24 -left-20 h-64 w-64 rounded-full bg-[#5B4632]/40 blur-3xl" />

      {/* Animated SVG AI Brain IQ Microchip + 45° PCB Circuit Traces + Floating File/PDF Icons */}
      <svg
        viewBox="0 0 600 460"
        preserveAspectRatio="xMidYMid slice"
        className="absolute inset-0 h-full w-full"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="circuitBase" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#F4D9A0" stopOpacity="0.45" />
            <stop offset="50%" stopColor="#C8792C" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#F4D9A0" stopOpacity="0.16" />
          </linearGradient>

          <linearGradient id="pulseBeam" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#C8792C" stopOpacity="0" />
            <stop offset="40%" stopColor="#F4D9A0" stopOpacity="0.95" />
            <stop offset="70%" stopColor="#FFF7E2" stopOpacity="1" />
            <stop offset="100%" stopColor="#C8792C" stopOpacity="0" />
          </linearGradient>

          <radialGradient id="chipGlow" cx="50%" cy="50%" r="55%">
            <stop offset="0%" stopColor="#F4D9A0" stopOpacity="0.2" />
            <stop offset="65%" stopColor="#C8792C" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#1A110A" stopOpacity="0" />
          </radialGradient>

          <radialGradient id="nodeCore" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFF9E8" stopOpacity="1" />
            <stop offset="45%" stopColor="#F4D9A0" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#C8792C" stopOpacity="0" />
          </radialGradient>

          <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Central Microchip Frame (clean, no brain or IQ inside; P sits centered inside) */}
        <g opacity="0.72">
          {/* Outer chip body */}
          <rect
            x="196"
            y="132"
            width="208"
            height="196"
            rx="24"
            fill="url(#chipGlow)"
            stroke="#F4D9A0"
            strokeOpacity="0.42"
            strokeWidth="1.8"
          />
          {/* Inner chip frame */}
          <rect
            x="208"
            y="144"
            width="184"
            height="172"
            rx="18"
            fill="none"
            stroke="#C8792C"
            strokeOpacity="0.38"
            strokeWidth="1.2"
          />

          {/* Microchip pins on all 4 edges */}
          <g stroke="#F4D9A0" strokeOpacity="0.45" strokeWidth="2.2" strokeLinecap="round">
            {CHIP_PINS_TOP.map((x) => (
              <g key={`ptb-${x}`}>
                <line x1={x} y1="122" x2={x} y2="132" />
                <line x1={x} y1="328" x2={x} y2="338" />
              </g>
            ))}
            {CHIP_PINS_SIDE.map((y) => (
              <g key={`plr-${y}`}>
                <line x1="186" y1={y} x2="196" y2={y} />
                <line x1="404" y1={y} x2="414" y2={y} />
              </g>
            ))}
          </g>
        </g>

        {/* Static 45° PCB Circuit Traces */}
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          {CIRCUIT_TRACES.map((t) => (
            <path
              key={`base-${t.id}`}
              d={t.d}
              stroke="url(#circuitBase)"
              strokeWidth="1.4"
            />
          ))}
        </g>

        {/* Traveling Luminous Pulses along the PCB Circuit Traces */}
        <g fill="none" strokeLinecap="round" strokeLinejoin="round" filter="url(#softGlow)">
          {CIRCUIT_TRACES.map((t) => (
            <path
              key={`pulse-${t.id}`}
              d={t.d}
              stroke="url(#pulseBeam)"
              strokeWidth="2.2"
              strokeDasharray="52 260"
              className="animate-neural-pulse"
              style={
                {
                  '--pulse-duration': t.duration,
                  '--pulse-delay': t.delay,
                } as CSSProperties
              }
            />
          ))}
        </g>

        {/* Pulsing PCB Terminal Pad Circles */}
        <g filter="url(#softGlow)">
          {CIRCUIT_TRACES.map((t, idx) => (
            <g
              key={`pad-${t.id}`}
              className="animate-node-glow"
              style={
                {
                  '--glow-duration': `${2.4 + (idx % 4) * 0.45}s`,
                  '--glow-delay': `${(idx % 5) * 0.25}s`,
                } as CSSProperties
              }
            >
              <circle cx={t.nodeX} cy={t.nodeY} r={t.radius * 2.5} fill="url(#nodeCore)" opacity="0.5" />
              <circle
                cx={t.nodeX}
                cy={t.nodeY}
                r={t.radius}
                fill="#1D130B"
                stroke="#F4D9A0"
                strokeWidth="1.5"
              />
              <circle cx={t.nodeX} cy={t.nodeY} r={t.radius * 0.48} fill="#FFF7DE" />
            </g>
          ))}
        </g>

        {/* Floating Proposal File & PDF Icons */}
        <g filter="url(#softGlow)">
          {FLOATING_DOC_ICONS.map((doc, i) => (
            <g
              key={`doc-${i}`}
              transform={`translate(${doc.x}, ${doc.y}) scale(${doc.scale})`}
              className="animate-doc-float"
              style={
                {
                  '--doc-duration': doc.duration,
                  '--doc-delay': doc.delay,
                } as CSSProperties
              }
            >
              <rect
                x="-6"
                y="-6"
                width="36"
                height="42"
                rx="9"
                fill="#2E1F13"
                fillOpacity="0.65"
                stroke="#F4D9A0"
                strokeOpacity="0.35"
                strokeWidth="1"
              />
              <path
                d="M 4 2 H 15 L 21 8 V 27 A 2 2 0 0 1 19 29 H 4 A 2 2 0 0 1 2 27 V 4 A 2 2 0 0 1 4 2 Z"
                fill="#FFF8EA"
                fillOpacity="0.14"
                stroke="#F4D9A0"
                strokeOpacity="0.88"
                strokeWidth="1.35"
                strokeLinejoin="round"
              />
              <path
                d="M 15 2 V 8 H 21"
                fill="none"
                stroke="#F4D9A0"
                strokeOpacity="0.88"
                strokeWidth="1.35"
                strokeLinejoin="round"
              />
              {doc.kind === 'pdf' ? (
                <>
                  <rect
                    x="4.5"
                    y="15"
                    width="14"
                    height="8.5"
                    rx="2"
                    fill="#C8792C"
                    fillOpacity="0.92"
                  />
                  <text
                    x="11.5"
                    y="21"
                    textAnchor="middle"
                    fill="#FFF9F0"
                    fontSize="5.4"
                    fontWeight="700"
                    fontFamily="sans-serif"
                    letterSpacing="0.4"
                  >
                    PDF
                  </text>
                </>
              ) : (
                <g stroke="#F4D9A0" strokeOpacity="0.85" strokeWidth="1.3" strokeLinecap="round">
                  <line x1="6" y1="14" x2="17" y2="14" />
                  <line x1="6" y1="18.5" x2="17" y2="18.5" />
                  <line x1="6" y1="23" x2="13" y2="23" />
                </g>
              )}
            </g>
          ))}
        </g>
      </svg>
    </div>
  )
}
