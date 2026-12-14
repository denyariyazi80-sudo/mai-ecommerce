import { useEffect, useState } from 'react'
import { BadgeCheck, CalendarDays, Package, ShoppingBag, Star, Users, Repeat2, X } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Profile = {
  store: { id: number; name: string; slug: string; description: string; joined_at: string | null }
  seller: { display_name: string; legal_verified: boolean }
  statistics: { active_products: number; completed_units_sold: number; completed_orders: number; unique_buyers: number; repeat_buyers: number; repeat_buyer_rate: number }
  reputation: { average_rating: number | null; review_count: number }
  trust: { seller_identity_status: string; legal_status: string }
}
type Props = { storeId: number; request: Requester; onClose: () => void }

const number = (value: number) => new Intl.NumberFormat('id-ID').format(value)

export default function SellerTrustProfile({ storeId, request, onClose }: Props) {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    request(`/stores/${storeId}/trust-profile`)
      .then(data => { if (active) setProfile(data as Profile) })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : 'Profil toko belum dapat dimuat.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [request, storeId])

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-3" onClick={onClose}>
      <section role="dialog" aria-modal="true" aria-labelledby="seller-trust-title" onClick={event => event.stopPropagation()} className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-5 shadow-2xl">
        <div className="flex items-start justify-between gap-3">
          <div><p className="text-xs font-bold uppercase tracking-widest text-rose-600">RAMEIN TRUST ID</p><h2 id="seller-trust-title" className="mt-1 text-xl font-black text-slate-900">Identitas & reputasi toko</h2></div>
          <button onClick={onClose} aria-label="Tutup profil toko" className="rounded-full border p-2"><X size={18}/></button>
        </div>
        {loading ? <p className="py-12 text-center text-sm text-slate-500">Memuat profil toko...</p> : error ? <p role="alert" className="my-6 rounded-xl bg-rose-50 p-4 text-sm text-rose-700">{error}</p> : profile ? <>
          <div className="mt-5 rounded-2xl bg-gradient-to-r from-rose-50 to-orange-50 p-4">
            <div className="flex items-center gap-3"><div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-rose-600"><ShoppingBag size={27}/></div><div className="min-w-0 flex-1"><h3 className="truncate text-lg font-black text-slate-900">{profile.store.name}</h3><p className="text-xs text-slate-500">Pemilik: {profile.seller.display_name}</p><div className="mt-2 flex flex-wrap gap-2">{profile.seller.legal_verified ? <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-1 text-[11px] font-bold text-emerald-800"><BadgeCheck size={13}/> Legalitas terverifikasi</span> : <span className="rounded-full bg-amber-100 px-2 py-1 text-[11px] font-bold text-amber-800">Legalitas belum terverifikasi</span>}</div></div></div>
            {profile.store.description && <p className="mt-3 whitespace-pre-line text-sm leading-5 text-slate-600">{profile.store.description}</p>}
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="rounded-xl border p-3"><div className="flex items-center gap-2 text-slate-500"><Package size={15}/><span className="text-xs">Produk aktif</span></div><p className="mt-1 text-xl font-black">{number(profile.statistics.active_products)}</p></div>
            <div className="rounded-xl border p-3"><div className="flex items-center gap-2 text-slate-500"><ShoppingBag size={15}/><span className="text-xs">Unit terjual*</span></div><p className="mt-1 text-xl font-black">{number(profile.statistics.completed_units_sold)}</p></div>
            <div className="rounded-xl border p-3"><div className="flex items-center gap-2 text-slate-500"><Users size={15}/><span className="text-xs">Pembeli unik</span></div><p className="mt-1 text-xl font-black">{number(profile.statistics.unique_buyers)}</p></div>
            <div className="rounded-xl border p-3"><div className="flex items-center gap-2 text-slate-500"><Repeat2 size={15}/><span className="text-xs">Pembeli kembali</span></div><p className="mt-1 text-xl font-black">{number(profile.statistics.repeat_buyers)} <span className="text-xs font-semibold text-slate-500">({profile.statistics.repeat_buyer_rate}%)</span></p></div>
          </div>
          <div className="mt-4 flex items-center justify-between rounded-xl bg-slate-50 p-4"><div><p className="text-xs text-slate-500">Penilaian pembeli</p><p className="mt-1 text-sm font-bold text-slate-900">{profile.reputation.average_rating === null ? 'Belum ada penilaian' : `${profile.reputation.average_rating.toFixed(1)} / 5`}</p></div><div className="text-right"><p className="flex items-center justify-end gap-1 font-bold text-amber-600"><Star size={16} fill="currentColor"/>{profile.reputation.average_rating === null ? '—' : profile.reputation.average_rating.toFixed(1)}</p><p className="text-xs text-slate-500">{number(profile.reputation.review_count)} ulasan</p></div></div>
          <div className="mt-4 flex items-center gap-2 text-xs text-slate-500"><CalendarDays size={14}/>{profile.store.joined_at ? `Bergabung ${new Date(profile.store.joined_at).toLocaleDateString('id-ID', { month: 'long', year: 'numeric' })}` : 'Tanggal bergabung tidak tersedia'}</div>
          <p className="mt-3 text-[11px] leading-4 text-slate-400">*Unit terjual dihitung dari pesanan seller berstatus selesai/terkirim. Statistik berasal dari data transaksi RAMEIN. Data kontak pribadi dan nomor NIB tidak ditampilkan.</p>
        </> : null}
      </section>
    </div>
  )
}
