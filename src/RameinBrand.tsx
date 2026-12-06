import { maiLogo } from './maiLogo'

type Props = { compact?: boolean; light?: boolean }

export function RameinMark({ size = 52 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label="Ikon RAMEIN" xmlns="http://www.w3.org/2000/svg">
    <path d="M18 22V16a14 14 0 0 1 28 0v6" fill="none" stroke="#FF713D" strokeWidth="5" strokeLinecap="round"/>
    <rect x="8" y="20" width="48" height="39" rx="11" fill="#FF713D"/>
    <path d="M25 49V31h9c7 0 10 8 4 12l-5 3 7 3" fill="none" stroke="#FFF8ED" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M5 54c12 8 36 8 53-2" fill="none" stroke="#C8F169" strokeWidth="4" strokeLinecap="round"/>
    <path d="m48 8 5-6m2 12 7-2" stroke="#FF713D" strokeWidth="3" strokeLinecap="round"/>
  </svg>
}

export function RameinBrand({ compact = false, light = false }: Props) {
  return <span className="inline-flex items-center gap-2.5">
    <RameinMark size={compact ? 34 : 62}/>
    <span className="flex flex-col leading-none">
      <span className={`${compact ? 'text-xl sm:text-2xl' : 'text-[1.55rem] sm:text-3xl'} font-black tracking-[-0.055em] ${light ? 'text-white' : 'text-[#183B59]'}`}>RAME<span className="text-[#FF713D]">I</span><span className="text-[#72B82A]">N!</span></span>
      {!compact && <><span className={`mt-1 text-[10px] font-semibold tracking-wide ${light ? 'text-white/80' : 'text-[#183B59]/75'}`}>BELANJA MAKIN SERU, SEMUA IKUT TUMBUH.</span><span className="mt-2 inline-flex items-center gap-1.5 text-[10px] font-semibold text-slate-500"><img src={maiLogo} alt="" className="h-4 w-4 object-contain"/> by MAI Solution Hub</span></>}
      {compact && <span className="mt-1 inline-flex items-center gap-1 text-[8px] font-semibold text-slate-500"><img src={maiLogo} alt="" className="h-3 w-3 object-contain"/> by MAI Solution Hub</span>}
    </span>
  </span>
}
