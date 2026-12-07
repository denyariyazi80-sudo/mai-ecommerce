import { useEffect, useState } from 'react'
import { Banknote, Clock3, RefreshCw } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Cashout = { id: number; points_spent: number; gross_amount_idr: number; transfer_fee_idr: number; net_amount_idr: number; bank_name: string; account_holder_name: string; masked_account_number: string; status: string; admin_note?: string; transfer_reference?: string; created_at: string }
type Props = { request: Requester; notify: (message: string) => void; onBalance: (points: number) => void }
const money = (n: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(n)
const statusLabel: Record<string,string> = { pending: 'Menunggu verifikasi', approved: 'Disetujui · menunggu transfer', paid: 'Sudah dibayar', rejected: 'Ditolak · poin dikembalikan' }

export default function BuyerRewardCashout({ request, notify, onBalance }: Props) {
  const [rows, setRows] = useState<Cashout[]>([])
  const [balance, setBalance] = useState(0)
  const [form, setForm] = useState({ bank_name: '', account_holder_name: '', account_number: '' })
  const [busy, setBusy] = useState(false)
  const refresh = async () => {
    try {
      const [rewards, history] = await Promise.all([request('/rewards/me'), request('/rewards/cashouts/me')])
      setBalance(Number(rewards.balance_points || 0)); onBalance(Number(rewards.balance_points || 0))
      setRows(Array.isArray(history) ? history : [])
    } catch (e) { notify(e instanceof Error ? e.message : 'Data pencairan belum dapat dimuat') }
  }
  useEffect(() => { void refresh() }, [])
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true)
    try {
      await request('/rewards/cashouts', { method: 'POST', body: JSON.stringify(form) })
      setForm({ bank_name: '', account_holder_name: '', account_number: '' })
      notify('Pengajuan pencairan berhasil dikirim. Poin sudah direservasi sampai proses selesai.')
      await refresh()
    } catch (e) { notify(e instanceof Error ? e.message : 'Pengajuan pencairan gagal') }
    finally { setBusy(false) }
  }
  const active = rows.some(row => ['pending','approved'].includes(row.status))
  return <section className="mx-auto mt-4 grid max-w-7xl gap-4 lg:grid-cols-[0.9fr_1.1fr]">
    <form onSubmit={e=>void submit(e)} className="space-y-3 rounded-2xl border bg-white p-4 shadow-sm">
      <div className="flex items-center gap-2"><Banknote className="text-emerald-600"/><h3 className="font-black text-mai-forest">Pencairan Poin RAMEIN</h3></div>
      <div className="rounded-xl bg-emerald-50 p-3 text-sm"><p>Saldo tersedia: <strong>{balance.toLocaleString('id-ID')} poin</strong></p><p className="mt-1 text-xs text-slate-600">Minimal 120.000 poin = Rp12.000 bruto · biaya transfer Rp2.000 · diterima Rp10.000</p></div>
      <label className="block text-xs font-semibold text-slate-600">Nama bank<input required minLength={2} maxLength={100} value={form.bank_name} onChange={e=>setForm({...form,bank_name:e.target.value})} className="mt-1 w-full rounded-xl border p-2.5 text-sm" placeholder="Contoh: BCA"/></label>
      <label className="block text-xs font-semibold text-slate-600">Nama pemilik rekening<input required minLength={2} maxLength={120} value={form.account_holder_name} onChange={e=>setForm({...form,account_holder_name:e.target.value})} className="mt-1 w-full rounded-xl border p-2.5 text-sm" placeholder="Sesuai rekening"/></label>
      <label className="block text-xs font-semibold text-slate-600">Nomor rekening<input required minLength={6} maxLength={34} inputMode="numeric" pattern="[0-9]+" value={form.account_number} onChange={e=>setForm({...form,account_number:e.target.value.replace(/\D/g,'')})} className="mt-1 w-full rounded-xl border p-2.5 text-sm" placeholder="Nomor rekening"/></label>
      <p className="text-[11px] text-slate-500">Nomor rekening disimpan dalam bentuk terenkripsi. Pengajuan hanya dapat dilakukan satu kali selama pengajuan sebelumnya belum selesai.</p>
      <button disabled={busy || active || balance < 120000} className="w-full rounded-full bg-mai-forest px-4 py-3 text-sm font-bold text-white disabled:cursor-not-allowed disabled:bg-slate-300">{busy ? 'Mengirim…' : active ? 'Pengajuan masih diproses' : 'Ajukan pencairan Rp10.000'}</button>
    </form>
    <div className="rounded-2xl border bg-white p-4 shadow-sm"><div className="mb-3 flex items-center justify-between"><div className="flex items-center gap-2"><Clock3 className="text-orange-500"/><h3 className="font-black text-mai-forest">Riwayat pencairan</h3></div><button onClick={()=>void refresh()} aria-label="Muat ulang" className="rounded-full border p-2"><RefreshCw size={15}/></button></div>
      {rows.length ? <div className="space-y-2">{rows.map(row=><article key={row.id} className="rounded-xl border p-3"><div className="flex flex-wrap items-center justify-between gap-2"><strong className="text-sm">{money(row.net_amount_idr)}</strong><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold">{statusLabel[row.status] || row.status}</span></div><p className="mt-1 text-xs text-slate-500">{row.bank_name} · {row.masked_account_number} · {new Date(row.created_at).toLocaleString('id-ID')}</p>{row.admin_note && <p className="mt-2 text-xs text-slate-600">Catatan admin: {row.admin_note}</p>}{row.transfer_reference && <p className="mt-1 text-xs text-emerald-700">Referensi transfer: {row.transfer_reference}</p>}</article>)}</div> : <p className="text-sm text-slate-500">Belum ada pengajuan pencairan.</p>}
    </div>
  </section>
}
