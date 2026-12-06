import { useState } from 'react'
import type { FormEvent } from 'react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { request: Requester; notify: (message: string) => void }

export default function AdminRewardsManager({ request, notify }: Props) {
  const [mission, setMission] = useState({ title: 'Check-in Harian', description: 'Kunjungi RAMEIN setiap hari', reward_points: '10' })
  const [voucher, setVoucher] = useState({ code: '', title: '', description: '', points_cost: '100', discount_type: 'fixed', discount_value: '10000', min_spend_idr: '50000', stock_quantity: '50', expires_at: '' })
  const [busy, setBusy] = useState(false)
  const createMission = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true)
    try { await request('/rewards/admin/missions', { method: 'POST', body: JSON.stringify({ ...mission, mission_type: 'daily_checkin', reward_points: Number(mission.reward_points) }) }); notify('Misi harian berhasil dibuat.') }
    catch (err) { notify(err instanceof Error ? err.message : 'Gagal membuat misi') }
    finally { setBusy(false) }
  }
  const createVoucher = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true)
    try { await request('/rewards/admin/vouchers', { method: 'POST', body: JSON.stringify({ ...voucher, points_cost: Number(voucher.points_cost), discount_value: Number(voucher.discount_value), min_spend_idr: Number(voucher.min_spend_idr), stock_quantity: Number(voucher.stock_quantity), expires_at: voucher.expires_at ? new Date(voucher.expires_at).toISOString() : null }) }); notify('Voucher berhasil diterbitkan.'); setVoucher(v => ({ ...v, code: '', title: '' })) }
    catch (err) { notify(err instanceof Error ? err.message : 'Gagal membuat voucher') }
    finally { setBusy(false) }
  }
  return <section className="mx-auto mt-5 grid max-w-7xl gap-4 lg:grid-cols-2">
    <form onSubmit={e=>void createMission(e)} className="space-y-3 rounded-2xl border bg-white p-4"><h3 className="font-black text-mai-forest">Admin · Buat Misi</h3><input required minLength={3} value={mission.title} onChange={e=>setMission({...mission,title:e.target.value})} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Nama misi"/><textarea value={mission.description} onChange={e=>setMission({...mission,description:e.target.value})} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Deskripsi"/><input required type="number" min="1" max="10000" value={mission.reward_points} onChange={e=>setMission({...mission,reward_points:e.target.value})} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Hadiah poin"/><p className="text-xs text-slate-500">Saat ini hanya misi check-in harian yang didukung dan dibatasi satu klaim per hari per akun.</p><button disabled={busy} className="rounded-full bg-mai-forest px-4 py-2.5 text-sm font-bold text-white">Terbitkan Misi</button></form>
    <form onSubmit={e=>void createVoucher(e)} className="space-y-3 rounded-2xl border bg-white p-4"><h3 className="font-black text-mai-forest">Admin · Buat Voucher</h3><div className="grid grid-cols-2 gap-2"><input required value={voucher.code} onChange={e=>setVoucher({...voucher,code:e.target.value.toUpperCase()})} className="rounded-xl border p-2.5 text-sm" placeholder="KODE VOUCHER"/><input required value={voucher.title} onChange={e=>setVoucher({...voucher,title:e.target.value})} className="rounded-xl border p-2.5 text-sm" placeholder="Nama voucher"/></div><textarea value={voucher.description} onChange={e=>setVoucher({...voucher,description:e.target.value})} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Deskripsi"/><div className="grid grid-cols-2 gap-2"><select value={voucher.discount_type} onChange={e=>setVoucher({...voucher,discount_type:e.target.value})} className="rounded-xl border p-2.5 text-sm"><option value="fixed">Diskon nominal (Rp)</option><option value="percent">Diskon persen (%)</option></select><input required type="number" min="1" value={voucher.discount_value} onChange={e=>setVoucher({...voucher,discount_value:e.target.value})} className="rounded-xl border p-2.5 text-sm" placeholder="Nilai diskon"/></div><div className="grid grid-cols-3 gap-2"><input required type="number" min="1" value={voucher.points_cost} onChange={e=>setVoucher({...voucher,points_cost:e.target.value})} className="min-w-0 rounded-xl border p-2.5 text-sm" placeholder="Biaya poin"/><input required type="number" min="0" value={voucher.min_spend_idr} onChange={e=>setVoucher({...voucher,min_spend_idr:e.target.value})} className="min-w-0 rounded-xl border p-2.5 text-sm" placeholder="Min. belanja"/><input required type="number" min="0" value={voucher.stock_quantity} onChange={e=>setVoucher({...voucher,stock_quantity:e.target.value})} className="min-w-0 rounded-xl border p-2.5 text-sm" placeholder="Stok"/></div><label className="block text-xs text-slate-500">Masa berlaku (opsional)<input type="datetime-local" value={voucher.expires_at} onChange={e=>setVoucher({...voucher,expires_at:e.target.value})} className="mt-1 w-full rounded-xl border p-2.5 text-sm"/></label><button disabled={busy} className="rounded-full bg-orange-500 px-4 py-2.5 text-sm font-bold text-white">Terbitkan Voucher</button></form>
  </section>
}
