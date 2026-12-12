import { useEffect, useState } from 'react'
import { Star, Truck, Store } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>

type CourierSummary = {
  courier_name: string
  review_count: number
  average_rating: number
  average_punctuality: number
  average_handling: number
  average_attitude: number
}

export function CourierReputationPanel({ request }: { request: Requester }) {
  const [rows, setRows] = useState<CourierSummary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    request('/logistics/reviews/summary', { headers: {} })
      .then(result => { if (active) setRows(Array.isArray(result?.couriers) ? result.couriers : []) })
      .catch(() => { if (active) setRows([]) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [request])

  return <section className="mx-auto mt-5 max-w-7xl rounded-2xl border border-sky-100 bg-white p-4 shadow-sm sm:p-5">
    <div className="mb-3 flex items-center gap-3"><span className="rounded-xl bg-sky-100 p-3 text-sky-700"><Truck size={21}/></span><div><h2 className="font-black text-[#183B59]">Reputasi Jasa Pengiriman</h2><p className="text-xs text-slate-500">Penilaian buyer berdasarkan pengalaman pesanan yang sudah diterima.</p></div></div>
    {loading ? <p className="text-xs text-slate-500">Memuat reputasi ekspedisi...</p> : rows.length === 0 ? <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">Belum ada ulasan pengiriman yang dipublikasikan. Rating akan muncul setelah buyer menyelesaikan pesanan dan memberikan penilaian.</p> : <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{rows.map(row => <article key={row.courier_name} className="rounded-xl border border-slate-100 p-3"><div className="flex items-start justify-between gap-2"><h3 className="font-black text-slate-800">{row.courier_name}</h3><span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-black text-amber-700"><Star size={13} className="fill-amber-400"/> {row.average_rating.toFixed(2)}/5</span></div><p className="mt-1 text-[11px] text-slate-500">{row.review_count} ulasan buyer</p><div className="mt-3 grid grid-cols-3 gap-2 text-center"><div className="rounded-lg bg-slate-50 p-2"><p className="text-sm font-black">{row.average_punctuality.toFixed(1)}</p><p className="text-[10px] text-slate-500">Ketepatan</p></div><div className="rounded-lg bg-slate-50 p-2"><p className="text-sm font-black">{row.average_handling.toFixed(1)}</p><p className="text-[10px] text-slate-500">Paket</p></div><div className="rounded-lg bg-slate-50 p-2"><p className="text-sm font-black">{row.average_attitude.toFixed(1)}</p><p className="text-[10px] text-slate-500">Kurir</p></div></div></article>)}</div>}
  </section>
}

type StoreReview = { id: number; rating: number; communication_rating: number; fulfillment_rating: number; comment: string; created_at: string }

export function StoreExperienceSummary({ request, storeId }: { request: Requester; storeId: number }) {
  const [data, setData] = useState<{ average_rating: number | null; review_count: number; reviews: StoreReview[] } | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    setLoading(true)
    request(`/stores/${storeId}/reviews`, { headers: {} })
      .then(result => { if (active) setData(result) })
      .catch(() => { if (active) setData(null) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [request, storeId])

  return <section className="mt-4 rounded-2xl border border-emerald-100 bg-emerald-50/50 p-3">
    <div className="mb-2 flex items-center gap-2"><Store size={17} className="text-emerald-700"/><h3 className="text-sm font-black text-[#183B59]">Reputasi Seller</h3></div>
    {loading ? <p className="text-xs text-slate-500">Memuat ulasan toko...</p> : !data || !data.review_count ? <p className="text-xs text-slate-500">Belum ada ulasan seller yang dipublikasikan.</p> : <><div className="flex items-center gap-2"><span className="inline-flex items-center gap-1 text-lg font-black text-amber-600"><Star size={17} className="fill-amber-400"/> {Number(data.average_rating || 0).toFixed(2)}/5</span><span className="text-xs text-slate-500">dari {data.review_count} ulasan pembeli</span></div><div className="mt-2 space-y-2">{data.reviews.slice(0, 3).map(review => <article key={review.id} className="rounded-lg bg-white p-2"><p className="text-xs font-bold text-amber-700">★ {review.rating}/5 · Komunikasi {review.communication_rating}/5 · Pemrosesan {review.fulfillment_rating}/5</p>{review.comment && <p className="mt-1 whitespace-pre-line text-xs text-slate-600">{review.comment}</p>}<p className="mt-1 text-[10px] text-slate-400">{new Date(review.created_at).toLocaleDateString('id-ID')}</p></article>)}</div></>}
  </section>
}
