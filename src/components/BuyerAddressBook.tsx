import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { MapPin, Plus, Star, Trash2 } from 'lucide-react'

const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Address = {
  id: number; recipient_name: string; phone: string; label: string
  province: string; city: string; district: string; postal_code: string
  address_line: string; notes: string; is_default: boolean
}
type Props = { request: Requester; notify: (message: string) => void }
const emptyForm = {
  recipient_name: '', phone: '', label: 'Rumah', province: '', city: '',
  district: '', postal_code: '', address_line: '', notes: '', is_default: false,
}

export default function BuyerAddressBook({ request, notify }: Props) {
  const [addresses, setAddresses] = useState<Address[]>([])
  const [form, setForm] = useState(emptyForm)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const refresh = useCallback(async () => {
    const data = await request('/addresses')
    setAddresses(asArray<Address>(data))
  }, [request])
  useEffect(() => { void refresh().catch(e => notify(e instanceof Error ? e.message : 'Gagal memuat alamat')) }, [refresh, notify])

  function startEdit(item: Address) {
    setEditingId(item.id)
    setForm({
      recipient_name: item.recipient_name, phone: item.phone, label: item.label,
      province: item.province, city: item.city, district: item.district,
      postal_code: item.postal_code, address_line: item.address_line,
      notes: item.notes || '', is_default: item.is_default,
    })
    setOpen(true)
  }
  function reset() { setForm(emptyForm); setEditingId(null); setOpen(false) }
  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    try {
      await request(editingId ? `/addresses/${editingId}` : '/addresses', {
        method: editingId ? 'PUT' : 'POST', body: JSON.stringify(form),
      })
      await refresh()
      reset()
      notify(editingId ? 'Alamat berhasil diperbarui.' : 'Alamat baru berhasil disimpan.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menyimpan alamat') }
    finally { setBusy(false) }
  }
  async function makeDefault(id: number) {
    try { await request(`/addresses/${id}/default`, { method: 'POST' }); await refresh(); notify('Alamat utama diperbarui.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Gagal mengubah alamat utama') }
  }
  async function remove(id: number) {
    if (!window.confirm('Hapus alamat ini?')) return
    try { await request(`/addresses/${id}`, { method: 'DELETE' }); await refresh(); notify('Alamat dihapus.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Gagal menghapus alamat') }
  }
  const fields: { key: keyof typeof emptyForm; label: string; placeholder: string; wide?: boolean }[] = [
    { key: 'recipient_name', label: 'Nama penerima', placeholder: 'Nama lengkap' },
    { key: 'phone', label: 'Nomor HP', placeholder: '08xxxxxxxxxx' },
    { key: 'label', label: 'Label alamat', placeholder: 'Rumah / Kantor' },
    { key: 'province', label: 'Provinsi', placeholder: 'Jawa Barat' },
    { key: 'city', label: 'Kota/Kabupaten', placeholder: 'Bandung' },
    { key: 'district', label: 'Kecamatan', placeholder: 'Nama kecamatan' },
    { key: 'postal_code', label: 'Kode pos', placeholder: '40123' },
    { key: 'address_line', label: 'Alamat lengkap', placeholder: 'Jalan, nomor rumah, RT/RW, kelurahan', wide: true },
    { key: 'notes', label: 'Catatan kurir (opsional)', placeholder: 'Patokan atau instruksi tambahan', wide: true },
  ]
  return <section className="mx-auto mt-5 max-w-7xl rounded-3xl border border-orange-100 bg-white p-4 shadow-sm sm:p-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="flex items-center gap-2 text-lg font-black text-slate-900"><MapPin className="text-orange-500"/> Buku alamat</p><p className="mt-1 text-sm text-slate-500">Simpan alamat pengiriman agar checkout lebih cepat.</p></div>
      <button onClick={() => { if (open) reset(); else { setEditingId(null); setForm(emptyForm); setOpen(true) } }} className="inline-flex items-center gap-2 rounded-full bg-orange-500 px-4 py-2.5 text-sm font-bold text-white hover:bg-orange-600"><Plus size={16}/> Tambah alamat</button>
    </div>
    {addresses.length === 0 && !open && <p className="mt-5 rounded-2xl bg-orange-50 p-4 text-sm text-orange-800">Belum ada alamat tersimpan. Tambahkan alamat pengiriman pertama.</p>}
    <div className="mt-4 grid gap-3 md:grid-cols-2">
      {addresses.map(item => <article key={item.id} className={`rounded-2xl border p-4 ${item.is_default ? 'border-orange-300 bg-orange-50/60' : 'border-slate-200 bg-slate-50'}`}>
        <div className="flex items-start justify-between gap-2"><div><div className="flex flex-wrap items-center gap-2"><strong className="text-slate-900">{item.label}</strong>{item.is_default && <span className="rounded-full bg-orange-500 px-2 py-0.5 text-[10px] font-bold text-white">UTAMA</span>}</div><p className="mt-1 text-sm font-semibold text-slate-800">{item.recipient_name} · {item.phone}</p></div><MapPin size={18} className="shrink-0 text-orange-500"/></div>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.address_line}, {item.district}, {item.city}, {item.province} {item.postal_code}</p>
        {item.notes && <p className="mt-1 text-xs text-slate-500">Catatan: {item.notes}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          {!item.is_default && <button onClick={() => void makeDefault(item.id)} className="inline-flex items-center gap-1 rounded-full border border-orange-200 px-3 py-1.5 text-xs font-bold text-orange-700"><Star size={13}/> Jadikan utama</button>}
          <button onClick={() => startEdit(item)} className="rounded-full border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700">Edit</button>
          <button onClick={() => void remove(item.id)} className="inline-flex items-center gap-1 rounded-full border border-red-100 px-3 py-1.5 text-xs font-bold text-red-600"><Trash2 size={13}/> Hapus</button>
        </div>
      </article>)}
    </div>
    {open && <form onSubmit={save} className="mt-5 rounded-2xl border border-orange-100 bg-[#FFFAF3] p-4">
      <h3 className="mb-3 font-black text-slate-900">{editingId ? 'Ubah alamat' : 'Alamat baru'}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        {fields.map(field => <label key={field.key} className={field.wide ? 'sm:col-span-2' : ''}><span className="mb-1 block text-xs font-bold text-slate-600">{field.label}</span>{field.key === 'address_line' || field.key === 'notes' ? <textarea required={field.key === 'address_line'} minLength={field.key === 'address_line' ? 8 : undefined} maxLength={field.key === 'address_line' ? 500 : 300} rows={field.key === 'address_line' ? 2 : 2} value={String(form[field.key])} onChange={e => setForm(v => ({ ...v, [field.key]: e.target.value }))} placeholder={field.placeholder} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-orange-400"/> : <input required minLength={field.key === 'postal_code' ? 5 : 2} maxLength={field.key === 'postal_code' ? 10 : field.key === 'phone' ? 30 : 120} value={String(form[field.key])} onChange={e => setForm(v => ({ ...v, [field.key]: e.target.value }))} placeholder={field.placeholder} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-orange-400"/>}</label>)}
      </div>
      <label className="mt-3 flex items-center gap-2 text-sm font-semibold text-slate-700"><input type="checkbox" checked={form.is_default} onChange={e => setForm(v => ({ ...v, is_default: e.target.checked }))}/> Jadikan alamat utama</label>
      <div className="mt-4 flex gap-2"><button disabled={busy} className="rounded-full bg-orange-500 px-5 py-2.5 text-sm font-bold text-white disabled:opacity-50">{busy ? 'Menyimpan...' : 'Simpan alamat'}</button><button type="button" onClick={reset} className="rounded-full border border-slate-200 px-5 py-2.5 text-sm font-bold text-slate-600">Batal</button></div>
    </form>}
  </section>
}
