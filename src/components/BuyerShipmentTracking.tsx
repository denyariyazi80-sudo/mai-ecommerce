import { useState } from 'react'
import { MapPin, Truck, ChevronDown, ChevronUp } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Order = { order_number: string; status: string; shipments?: { store_id: number; status: string; courier_name?: string | null; tracking_number?: string | null }[] }
type Event = { status: string; description: string; occurred_at: string }
type Shipment = { seller_order_id: number; courier_name?: string | null; tracking_number?: string | null; shipment_status: string; events: Event[] }
type Props = { request: Requester; orders: Order[]; notify: (message: string) => void }

export default function BuyerShipmentTracking({ request, orders, notify }: Props) {
  const [expanded, setExpanded] = useState<string | null>(null)
  const [data, setData] = useState<Record<string, Shipment[]>>({})
  const [loading, setLoading] = useState<string | null>(null)

  const load = async (orderNumber: string) => {
    if (expanded === orderNumber) { setExpanded(null); return }
    setExpanded(orderNumber)
    if (data[orderNumber]) return
    setLoading(orderNumber)
    try {
      const result = await request(`/logistics/orders/${encodeURIComponent(orderNumber)}/tracking`)
      setData(current => ({ ...current, [orderNumber]: Array.isArray(result?.shipments) ? result.shipments as Shipment[] : [] }))
    } catch (error) { notify(error instanceof Error ? error.message : 'Tracking belum dapat dimuat.') }
    finally { setLoading(null) }
  }

  const trackedOrders = orders.filter(order => order.shipments?.some(shipment => shipment.courier_name || shipment.tracking_number))
  if (!trackedOrders.length) return null

  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-sky-200 bg-white p-4 shadow-sm">
    <div className="mb-3 flex items-center gap-3"><div className="rounded-xl bg-sky-100 p-3 text-sky-700"><Truck size={21}/></div><div><h2 className="font-black text-[#183B59]">Lacak Pesanan</h2><p className="text-xs text-slate-500">Lihat informasi kurir dan riwayat pengiriman.</p></div></div>
    <div className="space-y-2">{trackedOrders.map(order => <div key={order.order_number} className="rounded-xl border border-slate-100 p-3">
      <button type="button" onClick={() => void load(order.order_number)} className="flex w-full items-center justify-between gap-3 text-left"><span><span className="block text-sm font-bold">{order.order_number}</span><span className="block text-xs text-slate-500">{order.shipments?.map(item => [item.courier_name || 'Kurir', item.tracking_number || 'Resi belum tersedia'].join(' · ')).join(' | ')}</span></span>{expanded === order.order_number ? <ChevronUp size={18}/> : <ChevronDown size={18}/>}</button>
      {expanded === order.order_number && <div className="mt-3 border-t border-slate-100 pt-3">{loading === order.order_number ? <p className="text-xs text-slate-500">Memuat tracking...</p> : (data[order.order_number] || []).map(shipment => <div key={shipment.seller_order_id} className="mb-3 last:mb-0"><p className="text-xs font-bold text-slate-700">{shipment.courier_name || 'Kurir'} · {shipment.tracking_number || 'Resi belum tersedia'}</p>{shipment.events.length ? <ol className="mt-2 space-y-2">{shipment.events.map((event, index) => <li key={index} className="flex gap-2 text-xs"><MapPin size={14} className="mt-0.5 shrink-0 text-sky-600"/><span><b>{event.status}</b><span className="block text-slate-500">{event.description} · {new Date(event.occurred_at).toLocaleString('id-ID')}</span></span></li>)}</ol> : <p className="mt-1 text-xs text-slate-500">Belum ada pembaruan tracking dari ekspedisi. Nomor resi tetap dapat digunakan untuk pengecekan di situs kurir.</p>}</div>)}</div>}
    </div>)}</div>
  </section>
}
