import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Ticket = { id: number; ticket_number: string; category: string; subject: string; status: string; priority: string; created_at: string; messages: { id: number; sender_user_id: number; message: string; created_at: string }[] }
type Props = { request: Requester; notify: (message: string) => void; role: string }

const statusLabel: Record<string, string> = {
  open: 'Baru', in_progress: 'Diproses', waiting_user: 'Menunggu pembeli', resolved: 'Selesai', closed: 'Ditutup',
}

export default function SupportCenter({ request, notify, role }: Props) {
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [selected, setSelected] = useState<Ticket | null>(null)
  const [category, setCategory] = useState('order')
  const [subject, setSubject] = useState('')
  const [message, setMessage] = useState('')
  const [reply, setReply] = useState('')
  const [filter, setFilter] = useState('open')
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const data = await request(`/support/tickets${role === 'admin' && filter ? `?status=${filter}` : ''}`)
      setTickets(Array.isArray(data) ? data : [])
    } catch (error) { notify(error instanceof Error ? error.message : 'Gagal memuat tiket bantuan') }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [filter, role])

  const create = async (event: FormEvent) => {
    event.preventDefault()
    try {
      const ticket = await request('/support/tickets', { method: 'POST', body: JSON.stringify({ category, subject, message }) })
      setSelected(ticket); setSubject(''); setMessage(''); await load(); notify('Tiket bantuan berhasil dibuat.')
    } catch (error) { notify(error instanceof Error ? error.message : 'Gagal membuat tiket') }
  }
  const sendReply = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!selected) return
    try {
      const ticket = await request(`/support/tickets/${selected.ticket_number}/messages`, { method: 'POST', body: JSON.stringify({ message: reply }) })
      setSelected(ticket); setReply(''); await load()
    } catch (error) { notify(error instanceof Error ? error.message : 'Gagal mengirim balasan') }
  }
  const changeStatus = async (status: string) => {
    if (!selected) return
    try {
      const ticket = await request(`/support/tickets/${selected.ticket_number}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
      setSelected(ticket); await load()
    } catch (error) { notify(error instanceof Error ? error.message : 'Gagal mengubah status') }
  }

  return <section className="mx-auto my-6 grid max-w-7xl gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-[minmax(250px,0.8fr)_minmax(0,1.2fr)]">
    <div>
      <div className="mb-3 flex items-center justify-between gap-2"><div><h2 className="text-lg font-black text-mai-forest">Pusat Bantuan</h2><p className="text-xs text-slate-500">Buat tiket dan pantau tindak lanjut tim MAI</p></div>
        {role === 'admin' && <select value={filter} onChange={e => setFilter(e.target.value)} className="rounded-lg border p-2 text-xs">{Object.entries(statusLabel).map(([v,l]) => <option key={v} value={v}>{l}</option>)}</select>}
      </div>
      {role !== 'admin' && <form onSubmit={create} className="mb-4 space-y-2 rounded-xl bg-slate-50 p-3">
        <select value={category} onChange={e => setCategory(e.target.value)} className="w-full rounded-lg border p-2 text-sm"><option value="account">Akun</option><option value="product">Produk</option><option value="order">Pesanan</option><option value="payment">Pembayaran</option><option value="shipping">Pengiriman</option><option value="seller">Toko/Seller</option><option value="other">Lainnya</option></select>
        <input required minLength={5} maxLength={160} value={subject} onChange={e => setSubject(e.target.value)} placeholder="Subjek bantuan" className="w-full rounded-lg border p-2 text-sm"/>
        <textarea required minLength={10} maxLength={5000} value={message} onChange={e => setMessage(e.target.value)} placeholder="Jelaskan kendala yang dialami..." className="min-h-20 w-full rounded-lg border p-2 text-sm"/>
        <button className="rounded-lg bg-mai-forest px-4 py-2 text-sm font-bold text-white">Kirim tiket</button>
      </form>}
      <div className="max-h-[430px] space-y-2 overflow-auto">{loading && <p className="text-sm text-slate-500">Memuat tiket...</p>}{tickets.map(ticket => <button key={ticket.id} onClick={() => setSelected(ticket)} className={`w-full rounded-xl border p-3 text-left ${selected?.id === ticket.id ? 'border-mai-forest bg-lime-50' : 'border-slate-200'}`}><div className="flex justify-between gap-2"><strong className="text-sm">{ticket.subject}</strong><span className="text-[10px] text-slate-500">{statusLabel[ticket.status] || ticket.status}</span></div><p className="mt-1 text-[10px] text-slate-500">{ticket.ticket_number} · {ticket.category}</p></button>)}{!loading && tickets.length === 0 && <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">Belum ada tiket bantuan.</p>}</div>
    </div>
    <div className="rounded-xl bg-slate-50 p-3">
      {!selected ? <div className="flex min-h-48 items-center justify-center text-center text-sm text-slate-500">Pilih tiket untuk melihat percakapan.</div> : <>
        <div className="flex flex-wrap items-start justify-between gap-2 border-b pb-3"><div><h3 className="font-bold text-mai-forest">{selected.subject}</h3><p className="text-xs text-slate-500">{selected.ticket_number} · {statusLabel[selected.status] || selected.status}</p></div>{role === 'admin' && <select value={selected.status} onChange={e => void changeStatus(e.target.value)} className="rounded-lg border p-2 text-xs">{Object.entries(statusLabel).map(([v,l]) => <option key={v} value={v}>{l}</option>)}</select>}</div>
        <div className="my-3 max-h-72 space-y-2 overflow-auto">{selected.messages.map(item => <div key={item.id} className="rounded-lg bg-white p-3 text-sm"><p className="whitespace-pre-wrap">{item.message}</p><p className="mt-1 text-[10px] text-slate-400">{new Date(item.created_at).toLocaleString('id-ID')}</p></div>)}</div>
        { !['resolved','closed'].includes(selected.status) && <form onSubmit={sendReply} className="flex gap-2"><input required value={reply} onChange={e => setReply(e.target.value)} placeholder="Tulis balasan..." className="min-w-0 flex-1 rounded-lg border bg-white p-2 text-sm"/><button className="rounded-lg bg-mai-forest px-4 text-sm font-bold text-white">Kirim</button></form>}
      </>}
    </div>
  </section>
}
