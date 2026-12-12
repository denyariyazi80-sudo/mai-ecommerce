import { useCallback, useEffect, useState } from 'react'
import { Loader2, Truck, PackageCheck } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { request: Requester; notify: (message: string) => void }
type SellerOrder = { seller_order_id: number; order_number: string; status: string; courier_name?: string | null; tracking_number?: string | null; total_amount_idr: number }
type Provider = { code: string; display_name: string; integration_type: string }

export default function SellerLogisticsCenter({ request, notify }: Props) {
  const [orders, setOrders] = useState<SellerOrder[]>([])
  const [providers, setProviders] = useState<Provider[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState<number | null>(null)
  const [forms, setForms] = useState<Record<number, { courier_code: string; service_name: string; tracking_number: string; shipping_cost_idr: string }>>({})

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [orderData, providerData] = await Promise.all([request('/seller/orders'), request('/logistics/providers')])
      setOrders(Array.isArray(orderData) ? orderData as SellerOrder[] : [])
      setProviders(Array.isArray(providerData) ? providerData as Provider[] : [])
    } catch (error) { notify(error instanceof Error ? `Logistik seller: ${error.message}` : 'Data pengiriman belum dapat dimuat.') }
    finally { setLoading(false) }
  }, [request, notify])

  useEffect(() => { void refresh() }, [refresh])

  const updateForm = (id: number, patch: Partial<{ courier_code: string; service_name: string; tracking_number: string; shipping_cost_idr: string }>) => {
    setForms(current => {
      const existing = current[id] || {
        courier_code: providers[0]?.code || 'manual',
        service_name: '',
        tracking_number: '',
        shipping_cost_idr: '',
      }
      return { ...current, [id]: { ...existing, ...patch } }
    })
  }

  const save = async (order: SellerOrder) => {
    const form = forms[order.seller_order_id] || { courier_code: providers[0]?.code || 'manual', service_name: '', tracking_number: '', shipping_cost_idr: '' }
    setSaving(order.seller_order_id)
    try {
      await request(`/logistics/seller-orders/${order.seller_order_id}/manual-shipment`, {
        method: 'POST',
        body: JSON.stringify({ courier_code: form.courier_code, service_name: form.service_name, tracking_number: form.tracking_number, ...(form.shipping_cost_idr !== '' ? { shipping_cost_idr: Number(form.shipping_cost_idr) } : {}) }),
      })
      notify(`Resi ${form.tracking_number} berhasil dicatat.`)
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Data pengiriman gagal disimpan.') }
    finally { setSaving(null) }
  }

  if (loading) return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border bg-white p-4"><Loader2 size={20} className="animate-spin text-orange-500"/></section>
  if (!orders.length) return null

  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-sky-200 bg-white p-4 shadow-sm sm:p-5">
    <div className="mb-3 flex items-center gap-3"><div className="rounded-xl bg-sky-100 p-3 text-sky-700"><Truck size={22}/></div><div><h2 className="font-black text-[#183B59]">RAMEIN Logistics Center</h2><p className="text-xs text-slate-500">Catat kurir dan nomor resi pesanan toko Anda.</p></div></div>
    <div className="space-y-3">{orders.filter(order => ['pending', 'processing'].includes(order.status)).map(order => {
      const form = forms[order.seller_order_id] || { courier_code: providers[0]?.code || 'jne', service_name: '', tracking_number: '', shipping_cost_idr: '' }
      return <div key={order.seller_order_id} className="rounded-xl border border-slate-100 p-3">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><div><p className="text-sm font-black">{order.order_number}</p><p className="text-xs text-slate-500">Status: {order.status}</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold">{order.courier_name || 'Kurir belum dipilih'}</span></div>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <select value={form.courier_code} onChange={event => updateForm(order.seller_order_id, { courier_code: event.target.value })} className="rounded-lg border border-slate-200 p-2 text-sm">{providers.map(provider => <option key={provider.code} value={provider.code}>{provider.display_name}</option>)}</select>
          <input value={form.service_name} onChange={event => updateForm(order.seller_order_id, { service_name: event.target.value })} placeholder="Layanan (REG, EZ, dll.)" className="rounded-lg border border-slate-200 p-2 text-sm"/>
          <input value={form.tracking_number} onChange={event => updateForm(order.seller_order_id, { tracking_number: event.target.value })} placeholder="Nomor resi / AWB" className="rounded-lg border border-slate-200 p-2 text-sm"/>
          <input type="number" min="0" value={form.shipping_cost_idr} onChange={event => updateForm(order.seller_order_id, { shipping_cost_idr: event.target.value })} placeholder="Ongkir (Rp, opsional)" className="rounded-lg border border-slate-200 p-2 text-sm"/>
        </div>
        <div className="mt-2 flex justify-end"><button type="button" disabled={saving === order.seller_order_id || !form.tracking_number.trim() || !form.courier_code} onClick={() => void save(order)} className="inline-flex items-center gap-2 rounded-full bg-[#183B59] px-4 py-2 text-xs font-bold text-white disabled:opacity-50"><PackageCheck size={15}/>{saving === order.seller_order_id ? 'Menyimpan...' : 'Simpan resi'}</button></div>
      </div>
    })}</div>
    <p className="mt-3 text-[11px] text-slate-500">Pencatatan resi manual aktif. Pemesanan kurir, cek tarif otomatis, cetak label, dan tracking API menunggu kerja sama serta kredensial resmi ekspedisi.</p>
  </section>
}
