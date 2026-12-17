import { cn } from '../../lib/utils'

interface BrandLogoProps {
  collapsed?: boolean
  size?: 'sm' | 'md' | 'lg'
  showTagline?: boolean
  surface?: 'sidebar' | 'light' | 'auto'
  bare?: boolean
  className?: string
}

const SIZE_MAP = {
  sm: { box: 'h-8 w-8 rounded-lg', img: 'h-6 w-6', title: 'text-base', tagline: 'text-[10px]' },
  md: { box: 'h-9 w-9 rounded-xl', img: 'h-7 w-7', title: 'text-lg', tagline: 'text-[10px]' },
  lg: { box: 'h-12 w-12 rounded-2xl', img: 'h-9 w-9', title: 'text-2xl', tagline: 'text-xs' },
} as const

export function BrandLogo({
  collapsed = false,
  size = 'md',
  showTagline = false,
  surface = 'auto',
  bare = false,
  className,
}: BrandLogoProps) {
  const s = SIZE_MAP[size]
  const baseTextClass =
    surface === 'sidebar'
      ? 'text-sidebar-foreground'
      : surface === 'light'
      ? 'text-[#2B1F14]'
      : 'text-[#2B1F14] dark:text-foreground'
  const taglineClass =
    surface === 'light' ? 'text-[#6B5A49]' : 'text-muted-foreground'

  return (
    <div className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      {bare ? (
        <img
          src="/proposiq-mark.png"
          alt="ProposIQ"
          className={cn('shrink-0 object-contain', s.box)}
        />
      ) : (
        <div
          className={cn(
            'relative flex shrink-0 items-center justify-center overflow-hidden border border-[#F4D9A0]/25 bg-gradient-to-br from-[#5B4632]/70 via-[#2E2218] to-[#17110C] shadow-sm shadow-[#C8792C]/15',
            s.box
          )}
        >
          <img
            src="/proposiq-mark.png"
            alt="ProposIQ"
            className={cn('object-contain drop-shadow-[0_1px_4px_rgba(244,217,160,0.25)]', s.img)}
          />
        </div>
      )}

      {!collapsed && (
        <div className="flex flex-col leading-none">
          <span className={cn('font-extrabold tracking-tight', s.title, baseTextClass)}>
            Propos
            <span className="bg-gradient-to-r from-[#F4D9A0] via-[#E5A952] to-[#C8792C] bg-clip-text text-transparent">
              IQ
            </span>
          </span>
          {showTagline && (
            <span
              className={cn(
                'mt-0.5 font-medium tracking-wide',
                taglineClass,
                s.tagline
              )}
            >
              Smart AI-Powered Proposal Creation
            </span>
          )}
        </div>
      )}
    </div>
  )
}
