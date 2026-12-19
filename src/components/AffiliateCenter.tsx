import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Product = { id: number; name: string; slug: string; price_idr: number; status: string }
type Props = { request: Requester; products: Product[]; notify: (message: string) => void; role: string }
type Commission = { order_id: number; product_id: number; eligible_sales_idr: number; commission_rate_bps: number; commission_amount_idr: number; status: string; created_at: string }
type Profile = { id: number; status: string; display_name: string; channel_url: string; commission_rate_bps: number; links: { id: number; product_id: number; code: string; click_count: number }[]; commissions?: Commission[] }
export default function AffiliateCenter({ request, products, notify, role }: Props) {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [name, setName] = useState('')
  const [channel, setChannel] = useState('')
  const [busy, setBusy] = useState(false)
  const [applications, setApplications] = useState<any[]>([])
  const [selectedProduct, setSelectedProduct] = useState('')
  const refresh = async () => {
    try { const p = await request('/affiliates/me'); setProfile(p) } catch { setProfile(null) }
    if (profile === null) { /* application status is represented by profile when present */ }
  }
  useEffect(() => { if (role === 'admin') void loadApplications(); else void refresh() }, [role])
  const apply = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true)
    try { await request('/affiliates/apply', { method: 'POST', body: JSON.stringify({ display_name: name, channel_url: channel }) }); await refresh(); notify('Pengajuan affiliate terkirim dan menunggu persetujuan admin.') }
    catch (err) { notify(err instanceof Error ? err.message : 'Pengajuan gagal') } finally { setBusy(false) }
  }
  const createLink = async () => {
    if (!selectedProduct) return
    setBusy(true)
    try { const result = await request('/affiliates/links', { method: 'POST', body: JSON.stringify({ product_id: Number(selectedProduct) }) }); await refresh(); await navigator.clipboard?.writeText(location.origin + result.share_path); notify('Tautan affiliate dibuat dan disalin.') }
    catch (err) { notify(err instanceof Error ? err.message : 'Tautan gagal dibuat') } finally { setBusy(false) }
  }
  const loadApplications = async () => { try { setApplications(asArray<any>(await request('/admin/affiliate-applications?status=pending_review'))) } catch (err) { notify(err instanceof Error ? err.message : 'Gagal memuat antrean affiliate') } }
  const review = async (id: number, action: 'approve'|'reject') => {
    try { await request(`/admin/affiliate-applications/${id}/review`, { method: 'POST', body: JSON.stringify({ action, commission_rate_bps: 500 }) }); await loadApplications(); notify('Pengajuan affiliate diperbarui.') }
    catch (err) { notify(err instanceof Error ? err.message : 'Gagal memproses') }
  }
  return <section className="mx-auto mt-5 max-w-7xl rounded-2xl border border-orange-200 bg-white p-5 shadow-sm">
    <div className="mb-4"><p className="text-xs font-bold uppercase tracking-wider text-orange-600">MAI Creator Economy</p><h2 className="text-xl font-black text-mai-forest">Affiliate & Creator Center</h2><p className="mt-1 text-sm text-slate-600">Promosikan produk RAMEIN melalui tautan khusus. Komisi belum dibayarkan otomatis.</p></div>
    {role === 'admin' ? null : !profile ? <form onSubmit={apply} className="grid gap-3 sm:grid-cols-2"><input required minLength={2} value={name} onChange={e=>setName(e.target.value)} placeholder="Nama creator" className="rounded-xl border px-3 py-2.5 text-sm"/><input required type="url" value={channel} onChange={e=>setChannel(e.target.value)} placeholder="URL kanal / media sosial" className="rounded-xl border px-3 py-2.5 text-sm"/><button disabled={busy} className="rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white sm:col-span-2">Daftar affiliate</button></form> : <><div className="rounded-xl bg-slate-50 p-3"><p className="text-sm font-bold">{profile.display_name}</p><p className="text-xs text-slate-500">Status: {profile.status} · Komisi kebijakan: {(profile.commission_rate_bps/100).toFixed(2)}%</p></div>{profile.status === 'approved' && <div className="mt-4 flex flex-col gap-2 sm:flex-row"><select value={selectedProduct} onChange={e=>setSelectedProduct(e.target.value)} className="min-w-0 flex-1 rounded-xl border px-3 py-2.5 text-sm"><option value="">Pilih produk aktif</option>{products.filter(p=>p.status==='active').map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><button disabled={busy || !selectedProduct} onClick={()=>void createLink()} className="rounded-full bg-orange-500 px-5 py-3 text-sm font-bold text-white disabled:opacity-50">Buat & salin tautan</button></div>}<div className="mt-4 space-y-2">{profile.links?.length ? profile.links.map(link=><div key={link.id} className="flex flex-wrap justify-between gap-2 rounded-xl border p-3 text-sm"><span>Produk #{link.product_id} · Kode {link.code}</span><b>{link.click_count} klik</b></div>) : <p className="text-sm text-slate-500">Belum ada tautan produk.</p>}</div></>}
    {profile && <div className="mt-5 border-t pt-4"><h3 className="font-bold text-mai-forest">Ringkasan komisi</h3><div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4"><div className="rounded-xl bg-slate-50 p-3"><p className="text-[11px] text-slate-500">Total tercatat</p><b>{(profile.commissions || []).reduce((sum, item) => sum + item.commission_amount_idr, 0).toLocaleString('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 })}</b></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-[11px] text-slate-500">Menunggu pembayaran</p><b>{(profile.commissions || []).filter(item => item.status === 'pending_payment').length}</b></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-[11px] text-slate-500">Menunggu barang diterima</p><b>{(profile.commissions || []).filter(item => item.status === 'pending_delivery').length}</b></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-[11px] text-slate-500">Layak dibayar</p><b>{(profile.commissions || []).filter(item => item.status === 'payable').length}</b></div></div><div className="mt-3 space-y-2">{profile.commissions?.length ? profile.commissions.map(item=><div key={item.order_id} className="flex flex-wrap justify-between gap-2 rounded-xl border p-3 text-sm"><div><b>Pesanan #{item.order_id}</b><p className="text-xs text-slate-500">Produk #{item.product_id} · Dasar komisi {(item.eligible_sales_idr).toLocaleString('id-ID', {style:'currency',currency:'IDR',maximumFractionDigits:0})}</p></div><div className="text-right"><b>{item.commission_amount_idr.toLocaleString('id-ID', {style:'currency',currency:'IDR',maximumFractionDigits:0})}</b><p className="text-xs text-slate-500">{({pending_payment:'Menunggu pembayaran',pending_delivery:'Menunggu konfirmasi diterima',payable:'Layak dibayar',reversed:'Dibatalkan/refund',void:'Tidak berlaku'} as Record<string,string>)[item.status] || item.status}</p></div></div>) : <p className="text-sm text-slate-500">Belum ada transaksi affiliate.</p>}</div><p className="mt-2 text-[11px] text-slate-500">Status “Layak dibayar” belum berarti dana sudah dicairkan; pencairan tetap melalui proses payout marketplace.</p></div>}
    {role === 'admin' && <div className="mt-5 border-t pt-4"><h3 className="mb-3 font-bold text-mai-forest">Antrean Persetujuan Affiliate</h3><button onClick={()=>void loadApplications()} className="mb-3 text-xs font-bold text-slate-600 underline">Muat ulang antrean</button>{applications.map(a=><div key={a.id} className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3 text-sm"><span>{a.display_name} · User #{a.user_id}</span><div className="flex gap-2"><button onClick={()=>void review(a.id,'approve')} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Setujui 5%</button><button onClick={()=>void review(a.id,'reject')} className="rounded-full border px-3 py-2 text-xs">Tolak</button></div></div>)}{applications.length === 0 && <p className="text-sm text-slate-500">Tidak ada pengajuan affiliate yang menunggu persetujuan.</p>}</div>}
  </section>
}
