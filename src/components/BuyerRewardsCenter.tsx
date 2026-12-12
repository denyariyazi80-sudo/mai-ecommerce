import { useEffect, useState } from 'react'
import { TicketPercent, CheckCircle2, Gift } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Mission = { id: number; title: string; description: string; reward_points: number; claimed_today: boolean }
type Voucher = { id: number; code: string; title: string; description: string; points_cost: number; discount_type: string; discount_value: number; min_spend_idr: number; stock_quantity: number }
type Redemption = { id: number; redemption_code: string; title: string; voucher_code: string; points_spent: number; status: string }
type Props = { request: Requester; notify: (message: string) => void; onBalance: (points: number) => void }

const money = (n: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(n)
const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

export default function BuyerRewardsCenter({ request, notify, onBalance }: Props) {
  const [missions, setMissions] = useState<Mission[]>([])
  const [vouchers, setVouchers] = useState<Voucher[]>([])
  const [redemptions, setRedemptions] = useState<Redemption[]>([])
  const [busy, setBusy] = useState<number | null>(null)
  const [loadError, setLoadError] = useState('')
  const refresh = async () => {
    const errors: string[] = []
    try { setMissions(asArray<Mission>(await request('/rewards/missions'))) }
    catch (error) { setMissions([]); errors.push(error instanceof Error ? `Misi reward: ${error.message}` : 'Misi reward gagal dimuat.') }
    try { setVouchers(asArray<Voucher>(await request('/rewards/vouchers'))) }
    catch (error) { setVouchers([]); errors.push(error instanceof Error ? `Voucher: ${error.message}` : 'Voucher gagal dimuat.') }
    try {
      const balance = await request('/rewards/me')
      onBalance(Number(balance.balance_points || 0))
    } catch (error) { errors.push(error instanceof Error ? `Saldo poin: ${error.message}` : 'Saldo poin gagal dimuat.') }
    try { setRedemptions(asArray<Redemption>(await request('/rewards/redemptions'))) }
    catch (error) { setRedemptions([]); errors.push(error instanceof Error ? `Riwayat voucher: ${error.message}` : 'Riwayat voucher gagal dimuat.') }
    setLoadError(errors.join(' '))
  }
  useEffect(() => { void refresh() }, [])
  const claim = async (id: number) => {
    setBusy(id)
    try { const result = await request(`/rewards/missions/${id}/claim`, { method: 'POST' }); onBalance(result.balance_points); notify(`Misi selesai! Kamu mendapat ${result.points_awarded} poin.`); await refresh() }
    catch (err) { notify(err instanceof Error ? err.message : 'Misi gagal diklaim') }
    finally { setBusy(null) }
  }
  const redeem = async (id: number) => {
    setBusy(id)
    try { const result = await request(`/rewards/vouchers/${id}/redeem`, { method: 'POST' }); onBalance(result.balance_points); notify(`Voucher berhasil ditukar. Kode: ${result.redemption_code}`); await refresh() }
    catch (err) { notify(err instanceof Error ? err.message : 'Voucher gagal ditukar') }
    finally { setBusy(null) }
  }
  return <section className="mx-auto mt-4 grid max-w-7xl gap-4 lg:grid-cols-2">
    {loadError && <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 lg:col-span-2">{loadError}</p>}
    <div className="rounded-2xl border bg-white p-4 shadow-sm"><div className="mb-3 flex items-center gap-2"><CheckCircle2 className="text-emerald-600"/><h3 className="font-black text-mai-forest">Misi RAMEIN</h3></div>
      {missions.length ? <div className="space-y-2">{missions.map(m=><article key={m.id} className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 p-3"><div><p className="text-sm font-bold">{m.title}</p><p className="text-xs text-slate-500">{m.description} · +{m.reward_points} poin</p></div><button disabled={m.claimed_today || busy===m.id} onClick={()=>void claim(m.id)} className="shrink-0 rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white disabled:bg-slate-300">{m.claimed_today ? 'Selesai hari ini' : 'Ambil poin'}</button></article>)}</div> : <p className="text-sm text-slate-500">Belum ada misi aktif. Nantikan misi berikutnya!</p>}
    </div>
    <div className="rounded-2xl border bg-white p-4 shadow-sm"><div className="mb-3 flex items-center gap-2"><TicketPercent className="text-orange-500"/><h3 className="font-black text-mai-forest">Tukar Poin dengan Voucher</h3></div>
      {vouchers.length ? <div className="space-y-2">{vouchers.map(v=><article key={v.id} className="flex items-center justify-between gap-3 rounded-xl border border-dashed border-orange-200 p-3"><div><p className="text-sm font-bold">{v.title}</p><p className="text-xs text-slate-500">{v.discount_type==='percent' ? `${v.discount_value}% diskon` : money(v.discount_value)} · Min. belanja {money(v.min_spend_idr)}</p><p className="mt-1 text-xs font-bold text-orange-600">{v.points_cost.toLocaleString('id-ID')} poin · Stok {v.stock_quantity}</p></div><button disabled={busy===v.id} onClick={()=>void redeem(v.id)} className="shrink-0 rounded-full bg-orange-500 px-3 py-2 text-xs font-bold text-white disabled:opacity-50">Tukar</button></article>)}</div> : <p className="text-sm text-slate-500">Belum ada voucher tersedia.</p>}
    </div>
    <div className="rounded-2xl border bg-white p-4 shadow-sm lg:col-span-2"><div className="mb-3 flex items-center gap-2"><Gift className="text-amber-500"/><h3 className="font-black text-mai-forest">Voucher Saya</h3></div>
      {redemptions.length ? <div className="grid gap-2 sm:grid-cols-2">{redemptions.map(item=><article key={item.id} className="rounded-xl border border-emerald-200 bg-emerald-50 p-3"><p className="text-sm font-bold">{item.title}</p><p className="mt-1 text-xs text-slate-600">Kode penukaran: <strong>{item.redemption_code}</strong></p><p className="text-xs text-slate-600">Kode voucher: {item.voucher_code} · {item.points_spent} poin</p><p className="mt-1 text-[11px] font-bold uppercase text-emerald-700">Status: {item.status}</p></article>)}</div> : <p className="text-sm text-slate-500">Voucher hasil penukaran akan tersimpan di sini.</p>}
    </div>
  </section>
}
