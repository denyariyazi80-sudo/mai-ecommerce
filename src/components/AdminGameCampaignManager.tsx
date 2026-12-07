import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Campaign = { id: number; title: string; game_type: string; question: string; is_active: boolean; starts_at?: string | null; ends_at?: string | null }
type Props = { request: Requester; notify: (message: string) => void }

const defaultPrizes = JSON.stringify([
  { points: 0, label: 'Belum beruntung', weight: 50 },
  { points: 10, label: '10 poin', weight: 30 },
  { points: 20, label: '20 poin', weight: 15 },
  { points: 50, label: '50 poin', weight: 5 },
], null, 2)

export default function AdminGameCampaignManager({ request, notify }: Props) {
  const [rows, setRows] = useState<Campaign[]>([])
  const [form, setForm] = useState({ title: '', game_type: 'quiz', question: '', answer: '', prizes: defaultPrizes, starts_at: '', ends_at: '' })
  const [busy, setBusy] = useState(false)
  const load = async () => { try { setRows(asArray<Campaign>(await request('/games/admin/campaigns'))) } catch (error) { notify(error instanceof Error ? error.message : 'Gagal memuat kampanye game') } }
  useEffect(() => { void load() }, [])
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true)
    try {
      const prizes = ['quiz', 'word', 'memory'].includes(form.game_type) ? [] : JSON.parse(form.prizes)
      await request('/games/admin/campaigns', { method: 'POST', body: JSON.stringify({
        ...form, prizes, starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
        ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      }) })
      notify('Kampanye game berhasil dibuat.'); setForm(v => ({ ...v, title: '', question: '', answer: '' })); await load()
    } catch (error) { notify(error instanceof Error ? error.message : 'Periksa format hadiah JSON dan data kampanye') }
    finally { setBusy(false) }
  }
  const toggle = async (row: Campaign) => {
    try { await request(`/games/admin/campaigns/${row.id}/status?is_active=${!row.is_active}`, { method: 'PATCH' }); await load(); notify('Status kampanye diperbarui.') }
    catch (error) { notify(error instanceof Error ? error.message : 'Gagal mengubah status') }
  }
  return <section className="mx-auto mt-5 grid max-w-7xl gap-4 lg:grid-cols-2">
    <form onSubmit={e => void submit(e)} className="space-y-3 rounded-2xl border bg-white p-4">
      <h3 className="font-black text-mai-forest">Admin · Kampanye RAMEIN Games</h3>
      <input required minLength={3} value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Nama kampanye" />
      <select value={form.game_type} onChange={e => setForm({ ...form, game_type: e.target.value })} className="w-full rounded-xl border p-2.5 text-sm"><option value="quiz">Quiz harian</option><option value="word">Tebak Kata</option><option value="memory">Cocokkan Kartu</option><option value="scratch">Scratch & Win</option><option value="spin">Spin & Win</option></select>
      {['quiz', 'word', 'memory'].includes(form.game_type) ? <><input required value={form.question} onChange={e => setForm({ ...form, question: e.target.value })} className="w-full rounded-xl border p-2.5 text-sm" placeholder={form.game_type === 'word' ? 'Petunjuk / tantangan tebak kata' : form.game_type === 'memory' ? 'Instruksi / petunjuk pasangan kartu' : 'Pertanyaan kuis'} /><input required value={form.answer} onChange={e => setForm({ ...form, answer: e.target.value })} className="w-full rounded-xl border p-2.5 text-sm" placeholder="Jawaban benar (hanya disimpan server)" /><p className="text-xs text-slate-500">Jawaban benar disimpan di server dan tidak ditampilkan kepada pemain.</p></> : <label className="block text-xs text-slate-600">Daftar hadiah dalam JSON: points, label, weight<textarea required rows={7} value={form.prizes} onChange={e => setForm({ ...form, prizes: e.target.value })} className="mt-1 w-full rounded-xl border p-2.5 font-mono text-xs" /></label>}
      <div className="grid grid-cols-2 gap-2"><label className="text-xs text-slate-500">Mulai<input type="datetime-local" value={form.starts_at} onChange={e => setForm({ ...form, starts_at: e.target.value })} className="mt-1 w-full rounded-xl border p-2" /></label><label className="text-xs text-slate-500">Berakhir<input type="datetime-local" value={form.ends_at} onChange={e => setForm({ ...form, ends_at: e.target.value })} className="mt-1 w-full rounded-xl border p-2" /></label></div>
      <p className="text-xs text-slate-500">Hadiah diundi di server berdasarkan bobot. Kampanye dengan jadwal di luar waktu aktif tidak ditampilkan kepada pembeli.</p>
      <button disabled={busy} className="rounded-full bg-mai-forest px-4 py-2.5 text-sm font-bold text-white">Simpan kampanye</button>
    </form>
    <div className="space-y-3 rounded-2xl border bg-white p-4"><h3 className="font-black text-mai-forest">Daftar kampanye</h3>
      {rows.length === 0 && <p className="text-sm text-slate-500">Belum ada kampanye yang dibuat.</p>}
      {rows.map(row => <div key={row.id} className="flex items-start justify-between gap-3 rounded-xl border p-3"><div><p className="font-bold">{row.title}</p><p className="text-xs text-slate-500">{row.game_type.toUpperCase()} · {row.question || 'Hadiah acak'}</p><p className="text-xs text-slate-500">{row.starts_at || 'Tanpa tanggal mulai'} – {row.ends_at || 'Tanpa tanggal akhir'}</p></div><button onClick={() => void toggle(row)} className={`rounded-full px-3 py-1.5 text-xs font-bold ${row.is_active ? 'bg-green-100 text-green-800' : 'bg-slate-100 text-slate-600'}`}>{row.is_active ? 'Aktif' : 'Nonaktif'}</button></div>)}
    </div>
  </section>
}
