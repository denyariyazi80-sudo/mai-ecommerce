import { useCallback, useEffect, useState } from 'react'
import { Loader2, ShieldCheck, Truck, Star, Eye, EyeOff } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { request: Requester; notify: (message: string) => void }
type Provider = { id: number; code: string; display_name: string; integration_type: string; enabled: boolean; production_enabled: boolean }
type Review = { id: number; seller_order_id: number; rating: number; comment: string; moderation_status: string; courier_name?: string; store_id?: number; buyer_user_id: number; created_at: string }
type Shipment = { id: number; seller_order_id: number; courier_code: string; tracking_number?: string | null; status: string; shipping_cost_idr?: number | null }

export default function AdminLogisticsReviewCenter({ request, notify }: Props) {
  const [providers, setProviders] = useState<Provider[]>([])
  const [sellerReviews, setSellerReviews] = useState<Review[]>([])
  const [deliveryReviews, setDeliveryReviews] = useState<Review[]>([])
  const [shipments, setShipments] = useState<Shipment[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [providerData, reviewData, shipmentData] = await Promise.all([
        request('/logistics/admin/providers'),
        request('/admin/reviews'),
        request('/logistics/admin/shipments'),
      ])
      setProviders(providerData as Provider[])
      setSellerReviews(reviewData.seller_reviews as Review[])
      setDeliveryReviews(reviewData.delivery_reviews as Review[])
      setShipments(shipmentData as Shipment[])
    } catch (error) { notify(error instanceof Error ? `Admin logistics/review: ${error.message}` : 'Data admin belum dapat dimuat.') }
    finally { setLoading(false) }
  }, [request, notify])

  useEffect(() => { void refresh() }, [refresh])

  const toggleProvider = async (provider: Provider) => {
    setSaving(`provider-${provider.id}`)
    try {
      await request(`/logistics/admin/providers/${provider.id}`, { method: 'PATCH', body: JSON.stringify({ enabled: !provider.enabled }) })
      notify(`${provider.display_name}: ${!provider.enabled ? 'diaktifkan' : 'dinonaktifkan'} untuk pencatatan manual.`)
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Pengaturan kurir gagal disimpan.') }
    finally { setSaving(null) }
  }

  const moderate = async (type: 'seller' | 'delivery', review: Review) => {
    const key = `${type}-${review.id}`
    setSaving(key)
    try {
      await request(`/admin/reviews/${type}/${review.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ moderation_status: review.moderation_status === 'published' ? 'hidden' : 'published' }),
      })
      notify('Status moderasi ulasan diperbarui.')
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Moderasi gagal disimpan.') }
    finally { setSaving(null) }
  }

  if (loading) return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border bg-white p-4"><Loader2 size={20} className="animate-spin text-orange-500"/></section>

  const courierReputation = deliveryReviews
    .filter(review => review.moderation_status === 'published')
    .reduce<Record<string, { count: number; total: number }>>((groups, review) => {
      const name = review.courier_name || 'Ekspedisi tidak diketahui'
      const current = groups[name] || { count: 0, total: 0 }
      current.count += 1
      current.total += review.rating
      groups[name] = current
      return groups
    }, {})

  const ReviewList = ({ title, type, rows }: { title: string; type: 'seller' | 'delivery'; rows: Review[] }) => <div className="space-y-2">
    <h3 className="text-sm font-black text-slate-800">{title} ({rows.length})</h3>
    {!rows.length && <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">Belum ada ulasan.</p>}
    {rows.map(review => <div key={review.id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-slate-100 p-3">
      <div className="min-w-0 flex-1"><p className="text-xs font-bold">{type === 'seller' ? `Toko #${review.store_id}` : review.courier_name || 'Kurir'} · Pesanan #{review.seller_order_id}</p><p className="my-1 flex items-center gap-1 text-xs text-amber-600"><Star size={13} className="fill-amber-400"/> {review.rating}/5 · <span className={review.moderation_status === 'published' ? 'text-emerald-700' : 'text-slate-500'}>{review.moderation_status}</span></p><p className="break-words text-xs text-slate-600">{review.comment || 'Tanpa komentar'}</p></div>
      <button type="button" disabled={saving === `${type}-${review.id}`} onClick={() => void moderate(type, review)} className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-2 text-xs font-bold">{review.moderation_status === 'published' ? <><EyeOff size={13}/> Sembunyikan</> : <><Eye size={13}/> Tampilkan</>}</button>
    </div>)}
  </div>

  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-violet-200 bg-white p-4 shadow-sm sm:p-5">
    <div className="mb-4 flex items-center gap-3"><div className="rounded-xl bg-violet-100 p-3 text-violet-700"><ShieldCheck size={22}/></div><div><h2 className="font-black text-[#183B59]">RAMEIN Admin Logistics & Review</h2><p className="text-xs text-slate-500">Pantau pengiriman dan moderasi pengalaman belanja.</p></div></div>
    <div className="grid gap-3 sm:grid-cols-3">
      <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Provider kurir</p><p className="text-2xl font-black">{providers.length}</p></div>
      <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Pengiriman tercatat</p><p className="text-2xl font-black">{shipments.length}</p></div>
      <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Ulasan masuk</p><p className="text-2xl font-black">{sellerReviews.length + deliveryReviews.length}</p></div>
    </div>
    <div className="mt-4 grid gap-4 lg:grid-cols-2">
      <div className="space-y-2"><h3 className="flex items-center gap-2 text-sm font-black"><Truck size={16}/> Provider kurir</h3>{providers.map(provider => <div key={provider.id} className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 p-3"><div><p className="text-sm font-bold">{provider.display_name}</p><p className="text-[11px] text-slate-500">{provider.integration_type} · API produksi: {provider.production_enabled ? 'aktif' : 'belum aktif'}</p></div><button type="button" disabled={saving === `provider-${provider.id}`} onClick={() => void toggleProvider(provider)} className={`rounded-full px-3 py-2 text-xs font-bold ${provider.enabled ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'}`}>{provider.enabled ? 'Aktif' : 'Nonaktif'}</button></div>)}</div>
      <div className="space-y-2"><h3 className="flex items-center gap-2 text-sm font-black"><Truck size={16}/> Pengiriman terbaru</h3>{shipments.slice(0, 8).map(item => <div key={item.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 p-3 text-xs"><span>#{item.seller_order_id} · {item.courier_code} · {item.tracking_number || 'Belum ada resi'}</span><b>{item.status}</b></div>)}{!shipments.length && <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">Belum ada pengiriman tercatat.</p>}</div>
    </div>
    <div className="mt-5 rounded-xl border border-sky-100 p-3">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-black"><Star size={16}/> Reputasi ekspedisi (ulasan terpublikasi)</h3>
      {Object.entries(courierReputation).length === 0
        ? <p className="text-xs text-slate-500">Belum ada ulasan ekspedisi yang dipublikasikan.</p>
        : <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(courierReputation).sort((a, b) => b[1].total / b[1].count - a[1].total / a[1].count).map(([name, score]) =>
          <div key={name} className="rounded-lg bg-slate-50 p-3"><p className="text-sm font-bold">{name}</p><p className="mt-1 text-lg font-black text-amber-600">★ {(score.total / score.count).toFixed(2)} / 5</p><p className="text-[11px] text-slate-500">{score.count} ulasan buyer</p></div>
        )}</div>}
      <p className="mt-2 text-[11px] text-slate-500">Rating ekspedisi dihitung terpisah dari rating seller. Ulasan tersembunyi tidak ikut perhitungan.</p>
    </div>
    <div className="mt-5 grid gap-5 lg:grid-cols-2"><ReviewList title="Ulasan seller" type="seller" rows={sellerReviews}/><ReviewList title="Ulasan kurir" type="delivery" rows={deliveryReviews}/></div>
    <p className="mt-4 text-[11px] text-slate-500">Aktivasi provider di sini hanya mengizinkan pencatatan manual. Integrasi API produksi tetap memerlukan persetujuan mitra, kredensial resmi, dan pengujian webhook.</p>
  </section>
}
