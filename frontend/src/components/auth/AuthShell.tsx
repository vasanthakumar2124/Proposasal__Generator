import type { ReactNode } from 'react'
import { BrandLogo } from '../brand/BrandLogo'
import { NeuralBrainBackground } from './NeuralBrainBackground'

interface AuthShellProps {
  title: string
  description?: string
  children: ReactNode
}

export function AuthShell({
  title,
  description,
  children,
}: AuthShellProps) {
  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F7F2E8] p-4 dark:bg-[#140F0A] sm:p-6 lg:p-10">
      {/* Soft warm outer ambient wash */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-[#F4D9A0]/40 blur-3xl dark:bg-[#5B4632]/30" />
        <div className="absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-[#C8792C]/15 blur-3xl dark:bg-[#C8792C]/20" />
      </div>

      {/* Executive Split Card matching Proposiq design */}
      <div className="relative z-10 grid w-full max-w-[1040px] overflow-hidden rounded-3xl border border-[#5B4632]/15 bg-white shadow-[0_24px_70px_-15px_rgba(91,70,50,0.28)] dark:border-[#F4D9A0]/15 lg:min-h-[620px] lg:grid-cols-12">
        {/* Left Animated Microchip & Circuit Traces Panel */}
        <div
          className="relative hidden overflow-hidden text-[#FFF9F0] lg:col-span-6 lg:block"
          style={{
            background:
              'linear-gradient(145deg, #1A110A 0%, #3E2A19 42%, #7D4E22 85%, #9B642B 100%)',
          }}
        >
          <NeuralBrainBackground />

          {/* Center floating 3D P emblem dead-centered inside the microchip box */}
          <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
            <div className="relative flex items-center justify-center">
              <div
                className="absolute h-44 w-44 rounded-full blur-2xl"
                style={{
                  background:
                    'radial-gradient(circle, rgba(244,217,160,0.42) 0%, rgba(200,121,44,0.18) 55%, transparent 75%)',
                }}
              />
              <img
                src="/proposiq-mark.png"
                alt="Proposiq AI Emblem"
                className="animate-emblem-float relative h-36 w-36 object-contain drop-shadow-[0_16px_32px_rgba(0,0,0,0.55)]"
              />
            </div>
          </div>

          {/* Bottom white tagline along hero footer */}
          <div className="pointer-events-none absolute inset-x-0 bottom-5 z-10 px-6 text-center">
            <p className="text-[13.5px] font-medium tracking-wide text-white drop-shadow-[0_1px_6px_rgba(0,0,0,0.5)]">
              Turn complex RFPs into Winning Proposals in minutes
            </p>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="flex flex-col justify-center bg-white px-6 py-10 text-[#241A12] sm:px-10 lg:col-span-6 lg:px-12">
          <div className="mx-auto w-full max-w-[380px]">
            {/* Full Proposiq brand lockup header (enlarged slightly) */}
            <div className="mb-8 flex flex-col items-center text-center">
              <BrandLogo size="lg" surface="light" bare className="gap-3" />
              <span className="mt-1.5 text-xs font-medium tracking-wide text-[#6B5A49]">
                Smart AI-Powered Proposal Creation
              </span>
            </div>

            <div className="mb-6 space-y-1">
              <h2 className="text-2xl font-bold tracking-tight text-[#241A12]">{title}</h2>
              {description && <p className="text-sm text-[#6B5A49]">{description}</p>}
            </div>

            {children}
          </div>
        </div>
      </div>
    </div>
  )
}
