import { useCallback, useEffect, useState } from 'react'
import { Loader2, Star, Truck, Store, PackageCheck } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { request: Requester; notify: (message: string) => void }
type EligibleOrder = {
  seller_order_id: number
  order_number: string
  store_id: number
  courier_name: string
  tracking_number?: string | null
  status: string
  products: { product_id: number; product_name: string }[]
  seller_reviewed: boolean
  delivery_reviewed: boolean
}

function Stars({ value, onChange, label }: { value: number; onChange: (value: number) => void; label: string }) {
  return <fieldset>
    <legend className="mb-1 text-xs font-bold text-slate-700">{label}</legend>
    <div className="flex gap-1" role="group" aria-label={label}>
      {[1, 2, 3, 4, 5].map(star => <button key={star} type="button" aria-label={`${star} bintang`} onClick={() => onChange(star)} className="rounded p-1 focus:outline-none focus:ring-2 focus:ring-orange-300">
        <Star size={22} className={star <= value ? 'fill-amber-400 text-amber-500' : 'text-slate-300'} />
      </button>)}
    </div>
  </fieldset>
}

export default function BuyerExperienceReview({ request, notify }: Props) {
  const [orders, setOrders] = useState<EligibleOrder[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [activeId, setActiveId] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [form, setForm] = useState({
    productRatings: {} as Record<number, number>,
    seller: 5, communication: 5, fulfillment: 5, sellerComment: '',
    delivery: 5, punctuality: 5, handling: 5, attitude: 5, deliveryComment: '',
  })

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const eligible = await request('/reviews/eligible') as EligibleOrder[]
      setOrders(Array.isArray(eligible) ? eligible : [])
      setLoadError('')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Layanan ulasan belum tersedia.'
      setLoadError(message)
      notify(`Ulasan belum dapat dimuat: ${message}`)
    } finally { setLoading(false) }
  }, [request, notify])

  useEffect(() => { void refresh() }, [refresh])

  const active = orders.find(order => order.seller_order_id === activeId) || null
  const setProductRating = (productId: number, rating: number) => setForm(current => ({ ...current, productRatings: { ...current.productRatings, [productId]: rating } }))

  const submit = async () => {
    if (!active) return
    if (active.products.some(product => !form.productRatings[product.product_id])) {
      notify('Berikan penilaian untuk setiap produk terlebih dahulu.')
      return
    }
    setBusy(true)
    try {
      await request(`/seller-orders/${active.seller_order_id}/experience-review`, {
        method: 'POST',
        body: JSON.stringify({
          seller_order_id: active.seller_order_id,
          product_ratings: form.productRatings,
          seller_rating: form.seller,
          seller_communication_rating: form.communication,
          seller_fulfillment_rating: form.fulfillment,
          seller_comment: form.sellerComment,
          delivery_rating: form.delivery,
          delivery_punctuality_rating: form.punctuality,
          delivery_handling_rating: form.handling,
          courier_attitude_rating: form.attitude,
          delivery_comment: form.deliveryComment,
        }),
      })
      notify('Terima kasih! Penilaian produk, seller, dan pengiriman berhasil dikirim.')
      setActiveId(null)
      setForm({ productRatings: {}, seller: 5, communication: 5, fulfillment: 5, sellerComment: '', delivery: 5, punctuality: 5, handling: 5, attitude: 5, deliveryComment: '' })
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Penilaian gagal dikirim.') }
    finally { setBusy(false) }
  }

  if (loading) return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-slate-200 bg-white p-4"><Loader2 className="animate-spin text-orange-500" size={20}/></section>
  return <section id="ramein-buyer-reviews" className="mx-auto mt-4 max-w-7xl rounded-2xl border border-orange-200 bg-white p-4 shadow-sm sm:p-5">
    <div className="mb-3 flex items-center gap-3"><div className="rounded-xl bg-orange-100 p-3 text-orange-600"><PackageCheck size={22}/></div><div><h2 className="font-black text-[#183B59]">Pengalaman Belanja RAMEIN</h2><p className="text-xs text-slate-500">Bagikan pengalaman setelah pesanan selesai.</p></div></div>
    {loadError && <div role="alert" className="mb-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800"><p className="font-bold">Layanan ulasan belum tersambung</p><p className="mt-1">Daftar pesanan yang bisa dinilai belum dapat diambil dari server. Silakan coba muat ulang setelah layanan tersedia.</p><button type="button" onClick={() => void refresh()} className="mt-2 rounded-full border border-amber-300 px-3 py-1.5 font-bold">Coba lagi</button></div>}
    {!active && orders.length === 0 && !loadError && <div className="rounded-xl bg-slate-50 p-4 text-sm text-slate-600">Belum ada pesanan selesai yang menunggu ulasan. Setelah pesanan diterima atau selesai, ulasan produk, seller, dan jasa pengiriman akan muncul di sini.</div>}
    {!active && orders.length > 0 && <div className="space-y-2">{orders.map(order => <div key={order.seller_order_id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 p-3">
      <div><p className="text-sm font-bold text-slate-800">{order.order_number}</p><p className="text-xs text-slate-500">{order.products.map(item => item.product_name).join(', ')}</p><p className="mt-1 text-xs text-slate-500">{order.seller_reviewed ? 'Seller sudah dinilai' : 'Seller belum dinilai'} · {order.delivery_reviewed ? 'Pengiriman sudah dinilai' : 'Pengiriman belum dinilai'}</p></div>
      <button type="button" onClick={() => setActiveId(order.seller_order_id)} className="rounded-full bg-[#183B59] px-4 py-2 text-xs font-bold text-white">Beri penilaian</button>
    </div>)}</div>}
    {active && <div className="space-y-4">
      <div className="flex items-center justify-between"><div><p className="text-sm font-black text-slate-800">{active.order_number}</p><p className="text-xs text-slate-500">Kurir: {active.courier_name}{active.tracking_number ? ` · Resi ${active.tracking_number}` : ''}</p></div><button type="button" onClick={() => setActiveId(null)} className="text-xs font-bold text-slate-500">Tutup</button></div>
      <div className="grid gap-4 md:grid-cols-3">
        <div className="space-y-3 rounded-xl bg-slate-50 p-3"><h3 className="flex items-center gap-2 text-sm font-black"><PackageCheck size={17}/> Penilaian produk</h3>{active.products.map(product => <Stars key={product.product_id} label={product.product_name} value={form.productRatings[product.product_id] || 0} onChange={value => setProductRating(product.product_id, value)}/>)}</div>
        <div className="space-y-3 rounded-xl bg-slate-50 p-3"><h3 className="flex items-center gap-2 text-sm font-black"><Store size={17}/> Penilaian seller</h3><Stars label="Pengalaman keseluruhan" value={form.seller} onChange={seller => setForm(current => ({ ...current, seller }))}/><Stars label="Komunikasi" value={form.communication} onChange={communication => setForm(current => ({ ...current, communication }))}/><Stars label="Pemrosesan pesanan" value={form.fulfillment} onChange={fulfillment => setForm(current => ({ ...current, fulfillment }))}/><textarea value={form.sellerComment} onChange={event => setForm(current => ({ ...current, sellerComment: event.target.value }))} maxLength={2000} rows={2} placeholder="Komentar untuk seller (opsional)" className="w-full rounded-lg border border-slate-200 p-2 text-xs"/></div>
        <div className="space-y-3 rounded-xl bg-slate-50 p-3"><h3 className="flex items-center gap-2 text-sm font-black"><Truck size={17}/> Penilaian pengiriman</h3><Stars label="Pengalaman keseluruhan" value={form.delivery} onChange={delivery => setForm(current => ({ ...current, delivery }))}/><Stars label="Ketepatan waktu" value={form.punctuality} onChange={punctuality => setForm(current => ({ ...current, punctuality }))}/><Stars label="Penanganan paket" value={form.handling} onChange={handling => setForm(current => ({ ...current, handling }))}/><Stars label="Sikap kurir" value={form.attitude} onChange={attitude => setForm(current => ({ ...current, attitude }))}/><textarea value={form.deliveryComment} onChange={event => setForm(current => ({ ...current, deliveryComment: event.target.value }))} maxLength={2000} rows={2} placeholder="Komentar pengiriman (opsional)" className="w-full rounded-lg border border-slate-200 p-2 text-xs"/></div>
      </div>
      <div className="flex flex-wrap justify-end gap-2"><button type="button" onClick={() => setActiveId(null)} className="rounded-full border border-slate-200 px-4 py-2 text-xs font-bold text-slate-600">Batal</button><button type="button" disabled={busy} onClick={() => void submit()} className="rounded-full bg-[#F15A35] px-5 py-2 text-xs font-black text-white disabled:opacity-60">{busy ? 'Mengirim...' : 'Kirim penilaian'}</button></div>
    </div>}
  </section>
}
