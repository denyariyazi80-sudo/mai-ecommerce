import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { role: string; request: Requester; notify: (message: string) => void }
type RFQ = { id: number; title: string; description: string; quantity: number; unit: string; target_price_idr: number | null; delivery_city: string; needed_by: string | null; status: string; created_at: string }
type Quote = { id: number; rfq_id: number; store_id: number; unit_price_idr: number; minimum_order_quantity: number; lead_time_days: number; notes: string; validity_days: number; status: string }
const money = (value: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value)
const arr = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : []

export default function B2BCenter({ role, request, notify }: Props) {
  const [rfqs, setRfqs] = useState<RFQ[]>([])
  const [quotes, setQuotes] = useState<Record<number, Quote[]>>({})
  const [selected, setSelected] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [drafts, setDrafts] = useState<Record<number, { unit_price_idr: string; minimum_order_quantity: string; lead_time_days: string; notes: string }>>({})
  const [form, setForm] = useState({ title: '', description: '', quantity: '', unit: 'pcs', target_price_idr: '', delivery_city: '', needed_by: '' })
  const isSeller = role === 'seller'
  const refresh = useCallback(async () => {
    const rows = await request(isSeller ? '/b2b/rfqs/open' : '/b2b/rfqs/me')
    setRfqs(arr<RFQ>(rows))
  }, [request, isSeller])
  useEffect(() => { void refresh().catch(e => notify(e instanceof Error ? e.message : 'Gagal memuat B2B')) }, [refresh, notify])

  async function loadQuotes(rfqId: number) {
    setSelected(rfqId)
    try {
      const rows = await request(`/b2b/rfqs/${rfqId}/quotations`)
      setQuotes(current => ({ ...current, [rfqId]: arr<Quote>(rows) }))
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal memuat penawaran') }
  }

  async function createRFQ(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    try {
      await request('/b2b/rfqs', { method: 'POST', body: JSON.stringify({
        title: form.title.trim(), description: form.description.trim(), quantity: Number(form.quantity),
        unit: form.unit.trim(), target_price_idr: form.target_price_idr ? Number(form.target_price_idr) : null,
        delivery_city: form.delivery_city.trim(), needed_by: form.needed_by || null,
      }) })
      setForm({ title: '', description: '', quantity: '', unit: 'pcs', target_price_idr: '', delivery_city: '', needed_by: '' })
      await refresh()
      notify('Permintaan pengadaan B2B berhasil diterbitkan.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menerbitkan permintaan') }
    finally { setBusy(false) }
  }

  async function sendQuote(rfq: RFQ) {
    const draft = drafts[rfq.id] || { unit_price_idr: '', minimum_order_quantity: '1', lead_time_days: '7', notes: '' }
    if (!Number(draft.unit_price_idr) || !Number(draft.minimum_order_quantity) || !Number(draft.lead_time_days)) {
      notify('Lengkapi harga satuan, MOQ, dan estimasi hari.')
      return
    }
    setBusy(true)
    try {
      await request(`/b2b/rfqs/${rfq.id}/quotations`, { method: 'POST', body: JSON.stringify({
        unit_price_idr: Number(draft.unit_price_idr), minimum_order_quantity: Number(draft.minimum_order_quantity),
        lead_time_days: Number(draft.lead_time_days), notes: draft.notes, validity_days: 7,
      }) })
      await refresh()
      notify('Penawaran harga berhasil dikirim kepada pembeli.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal mengirim penawaran') }
    finally { setBusy(false) }
  }

  async function acceptQuote(rfqId: number, quoteId: number) {
    if (!window.confirm('Terima penawaran ini? Permintaan akan ditandai awarded. Ini belum membuat PO atau pembayaran.')) return
    setBusy(true)
    try {
      await request(`/b2b/rfqs/${rfqId}/quotations/${quoteId}/accept`, { method: 'POST' })
      await refresh()
      await loadQuotes(rfqId)
      notify('Penawaran diterima. Tahap PO dan invoice akan menyusul.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menerima penawaran') }
    finally { setBusy(false) }
  }

  return <section className="mx-auto mt-5 max-w-7xl rounded-3xl border border-emerald-200 bg-white p-4 shadow-sm sm:p-6">
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div><p className="text-xs font-black uppercase tracking-[.18em] text-emerald-700">RAMEIN Business</p><h2 className="mt-1 text-xl font-black text-mai-forest sm:text-2xl">{isSeller ? 'Peluang pengadaan B2B' : 'Pengadaan bisnis · B2B'}</h2><p className="mt-1 max-w-2xl text-sm text-slate-600">{isSeller ? 'Temukan kebutuhan grosir dari pembeli bisnis dan kirimkan penawaran resmi.' : 'Ajukan kebutuhan grosir, terima penawaran dari seller, lalu pilih penawaran yang paling sesuai.'}</p></div>
      <span className="rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-800">{rfqs.length} {isSeller ? 'permintaan terbuka' : 'permintaan saya'}</span>
    </div>
    {!isSeller && <form onSubmit={e => void createRFQ(e)} className="mb-6 rounded-2xl bg-slate-50 p-4">
      <h3 className="mb-3 font-bold text-mai-forest">Buat permintaan pengadaan</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <input required minLength={3} maxLength={180} value={form.title} onChange={e => setForm({...form,title:e.target.value})} placeholder="Nama barang / kebutuhan" className="rounded-xl border bg-white px-3 py-3 text-sm"/>
        <input required minLength={2} value={form.delivery_city} onChange={e => setForm({...form,delivery_city:e.target.value})} placeholder="Kota pengiriman" className="rounded-xl border bg-white px-3 py-3 text-sm"/>
        <div className="grid grid-cols-[1fr_100px] gap-2"><input required type="number" min="1" value={form.quantity} onChange={e => setForm({...form,quantity:e.target.value})} placeholder="Jumlah" className="min-w-0 rounded-xl border bg-white px-3 py-3 text-sm"/><input required value={form.unit} onChange={e => setForm({...form,unit:e.target.value})} placeholder="Satuan" className="min-w-0 rounded-xl border bg-white px-3 py-3 text-sm"/></div>
        <input type="number" min="1" value={form.target_price_idr} onChange={e => setForm({...form,target_price_idr:e.target.value})} placeholder="Target harga / unit (opsional)" className="rounded-xl border bg-white px-3 py-3 text-sm"/>
        <input type="date" value={form.needed_by} onChange={e => setForm({...form,needed_by:e.target.value})} className="rounded-xl border bg-white px-3 py-3 text-sm"/>
        <textarea value={form.description} onChange={e => setForm({...form,description:e.target.value})} placeholder="Spesifikasi, merek, kualitas, kemasan, dan catatan lain" className="min-h-12 rounded-xl border bg-white px-3 py-3 text-sm sm:col-span-2"/>
      </div>
      <button disabled={busy} className="mt-3 rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white disabled:opacity-50">{busy ? 'Memproses…' : 'Terbitkan permintaan B2B'}</button>
    </form>}
    <div className="space-y-3">
      {rfqs.length ? rfqs.map(rfq => <article key={rfq.id} className="rounded-2xl border p-4">
        <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h3 className="font-bold text-slate-900">{rfq.title}</h3><span className={rfq.status === 'open' ? 'rounded-full bg-emerald-50 px-2 py-1 text-[10px] font-bold text-emerald-800' : 'rounded-full bg-slate-100 px-2 py-1 text-[10px] font-bold text-slate-600'}>{rfq.status === 'open' ? 'Terbuka' : 'Penawaran dipilih'}</span></div><p className="mt-1 text-sm text-slate-600">{rfq.quantity.toLocaleString('id-ID')} {rfq.unit} · {rfq.delivery_city}{rfq.needed_by ? ` · Dibutuhkan ${rfq.needed_by}` : ''}</p>{rfq.target_price_idr ? <p className="mt-1 text-xs text-slate-500">Target: {money(rfq.target_price_idr)} / unit</p> : null}{rfq.description && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{rfq.description}</p>}</div>
          {isSeller ? <span className="text-xs text-slate-500">RFQ #{rfq.id}</span> : <button type="button" onClick={() => void loadQuotes(rfq.id)} className="rounded-full border border-emerald-700 px-4 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-50">Lihat penawaran</button>}
        </div>
        {isSeller && rfq.status === 'open' && <div className="mt-4 grid gap-2 rounded-xl bg-slate-50 p-3 sm:grid-cols-2"><input type="number" min="1" placeholder="Harga satuan (IDR)" value={drafts[rfq.id]?.unit_price_idr || ''} onChange={e => setDrafts(v => ({...v,[rfq.id]:{unit_price_idr:e.target.value,minimum_order_quantity:v[rfq.id]?.minimum_order_quantity || '1',lead_time_days:v[rfq.id]?.lead_time_days || '7',notes:v[rfq.id]?.notes || ''}}))} className="rounded-lg border bg-white px-3 py-2.5 text-sm"/><div className="grid grid-cols-2 gap-2"><input type="number" min="1" placeholder="MOQ" value={drafts[rfq.id]?.minimum_order_quantity || '1'} onChange={e => setDrafts(v => ({...v,[rfq.id]:{unit_price_idr:v[rfq.id]?.unit_price_idr || '',minimum_order_quantity:e.target.value,lead_time_days:v[rfq.id]?.lead_time_days || '7',notes:v[rfq.id]?.notes || ''}}))} className="min-w-0 rounded-lg border bg-white px-3 py-2.5 text-sm"/><input type="number" min="1" placeholder="Lead time (hari)" value={drafts[rfq.id]?.lead_time_days || '7'} onChange={e => setDrafts(v => ({...v,[rfq.id]:{unit_price_idr:v[rfq.id]?.unit_price_idr || '',minimum_order_quantity:v[rfq.id]?.minimum_order_quantity || '1',lead_time_days:e.target.value,notes:v[rfq.id]?.notes || ''}}))} className="min-w-0 rounded-lg border bg-white px-3 py-2.5 text-sm"/></div><input placeholder="Catatan penawaran (opsional)" value={drafts[rfq.id]?.notes || ''} onChange={e => setDrafts(v => ({...v,[rfq.id]:{unit_price_idr:v[rfq.id]?.unit_price_idr || '',minimum_order_quantity:v[rfq.id]?.minimum_order_quantity || '1',lead_time_days:v[rfq.id]?.lead_time_days || '7',notes:e.target.value}}))} className="rounded-lg border bg-white px-3 py-2.5 text-sm sm:col-span-2"/><button type="button" disabled={busy} onClick={() => void sendQuote(rfq)} className="rounded-full bg-mai-forest px-4 py-2.5 text-xs font-bold text-white disabled:opacity-50 sm:col-span-2">Kirim penawaran</button></div>}
        {!isSeller && selected === rfq.id && <div className="mt-4 space-y-2 border-t pt-3">{(quotes[rfq.id] || []).length ? quotes[rfq.id].map(q => <div key={q.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3"><div><p className="font-bold text-mai-forest">{money(q.unit_price_idr)} / {rfq.unit}</p><p className="text-xs text-slate-600">MOQ {q.minimum_order_quantity} · Lead time {q.lead_time_days} hari · Berlaku {q.validity_days} hari</p>{q.notes && <p className="mt-1 text-xs text-slate-600">{q.notes}</p>}</div>{rfq.status === 'open' && q.status === 'sent' && <button type="button" disabled={busy} onClick={() => void acceptQuote(rfq.id,q.id)} className="rounded-full bg-emerald-700 px-4 py-2.5 text-xs font-bold text-white disabled:opacity-50">Pilih penawaran</button>}<span className="text-xs font-semibold text-slate-500">{q.status === 'accepted' ? 'Dipilih' : q.status === 'sent' ? 'Menunggu pilihan' : q.status}</span></div>) : <p className="text-sm text-slate-500">Belum ada penawaran. Seller akan melihat permintaan ini jika tokonya aktif.</p>}</div>}
      </article>) : <div className="rounded-2xl border border-dashed p-8 text-center"><p className="font-bold text-slate-700">{isSeller ? 'Belum ada permintaan pengadaan terbuka.' : 'Belum ada permintaan B2B.'}</p><p className="mt-1 text-sm text-slate-500">{isSeller ? 'Permintaan baru dari pembeli bisnis akan muncul di sini.' : 'Buat permintaan pertama untuk mulai menerima penawaran grosir.'}</p></div>}
    </div>
    <p className="mt-5 rounded-xl bg-amber-50 p-3 text-xs leading-5 text-amber-900">Catatan tahap MVP: menerima penawaran belum otomatis membuat Purchase Order, invoice, pengiriman, atau pembayaran. Jangan melakukan transfer sebelum dokumen dan instruksi pembayaran resmi tersedia.</p>
  </section>
}
