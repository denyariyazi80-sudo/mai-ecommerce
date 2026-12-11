const items = [
  ['admin-b2b', 'B2B & Pengadaan'],
  ['admin-affiliate', 'Affiliate & Creator'],
  ['admin-ads', 'Iklan & Campaign'],
  ['admin-operations', 'Operasional & Keuangan'],
  ['admin-support', 'Pusat Bantuan'],
  ['admin-rewards', 'Reward & Poin'],
  ['admin-games', 'Game & Misi'],
] as const

export default function AdminControlNav() {
  return <nav aria-label="Navigasi dashboard admin" className="sticky top-0 z-30 border-y border-slate-200 bg-white/95 px-3 py-3 shadow-sm backdrop-blur">
    <div className="mx-auto max-w-7xl">
      <div className="mb-2 flex items-center justify-between gap-2"><div><p className="text-xs font-black uppercase tracking-wider text-mai-green">Admin Control Center</p><p className="text-[11px] text-slate-500">Pilih modul operasional RAMEIN</p></div><a href="#admin-operations" className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Buka dashboard</a></div>
      <div className="flex gap-2 overflow-x-auto pb-1">{items.map(([id,label]) => <a key={id} href={`#${id}`} className="shrink-0 rounded-full border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-mai-green hover:text-mai-green">{label}</a>)}</div>
    </div>
  </nav>
}
