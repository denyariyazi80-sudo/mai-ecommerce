import { useEffect, useState } from 'react'
import { Banknote, RefreshCw } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Cashout = { id: number; user_id: number; username?: string; full_name?: string; points_spent: number; gross_amount_idr: number; transfer_fee_idr: number; net_amount_idr: number; bank_name: string; account_holder_name: string; masked_account_number: string; status: string; admin_note?: string; transfer_reference?: string; created_at: string }
type Props = { request: Requester; notify: (message: string) => void }
const money = (n: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(n)
export default function AdminRewardCashouts({ request, notify }: Props) {
  const [rows,setRows]=useState<Cashout[]>([])
  const [filter,setFilter]=useState('pending')
  const [busy,setBusy]=useState<number|null>(null)
  const [notes,setNotes]=useState<Record<number,string>>({})
  const [refs,setRefs]=useState<Record<number,string>>({})
  const [bankDetails,setBankDetails]=useState<Record<number,string>>({})
  const [revealing,setRevealing]=useState<number|null>(null)
  const refresh=async()=>{try{const data=await request('/rewards/admin/cashouts?status_filter='+filter);setRows(Array.isArray(data)?data:[])}catch(e){notify(e instanceof Error?e.message:'Gagal memuat pencairan')}}
  useEffect(()=>{void refresh()},[filter])
  const revealBank=async(id:number)=>{
    setRevealing(id)
    try{
      const data=await request('/rewards/admin/cashouts/'+id+'/bank-account')
      setBankDetails(current=>({...current,[id]:data.account_number}))
    }catch(e){notify(e instanceof Error?e.message:'Rekening tidak dapat ditampilkan')}
    finally{setRevealing(null)}
  }
  const action=async(id:number,kind:'approve'|'reject'|'mark-paid')=>{
    const note=(notes[id]||'').trim(), reference=(refs[id]||'').trim()
    if(kind==='reject'&&!note){notify('Alasan penolakan wajib diisi');return}
    if(kind==='mark-paid'&&reference.length<3){notify('Nomor referensi transfer wajib diisi');return}
    setBusy(id)
    try{
      const body=kind==='mark-paid'?{transfer_reference:reference,note}:{note}
      await request('/rewards/admin/cashouts/'+id+'/'+kind,{method:'POST',body:JSON.stringify(body)})
      notify(kind==='approve'?'Pengajuan disetujui.':kind==='reject'?'Pengajuan ditolak dan poin dikembalikan.':'Pencairan ditandai sudah dibayar.')
      await refresh()
    }catch(e){notify(e instanceof Error?e.message:'Aksi gagal diproses')}
    finally{setBusy(null)}
  }
  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border bg-white p-4 shadow-sm"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><Banknote className="text-emerald-600"/><h3 className="font-black text-mai-forest">Admin · Pencairan Poin</h3></div><div className="flex gap-2"><select value={filter} onChange={e=>setFilter(e.target.value)} className="rounded-xl border px-3 py-2 text-sm"><option value="pending">Menunggu</option><option value="approved">Disetujui</option><option value="paid">Dibayar</option><option value="rejected">Ditolak</option><option value="all">Semua</option></select><button onClick={()=>void refresh()} aria-label="Muat ulang" className="rounded-full border p-2"><RefreshCw size={15}/></button></div></div>
  {rows.length?<div className="space-y-3">{rows.map(row=><article key={row.id} className="rounded-xl border p-3"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-bold">{row.full_name||row.username||'Buyer'} <span className="text-xs font-normal text-slate-500">#{row.user_id}</span></p><p className="text-xs text-slate-500">{row.bank_name} · {row.account_holder_name} · {row.masked_account_number}</p><p className="mt-1 text-xs text-slate-500">{row.points_spent.toLocaleString('id-ID')} poin · {money(row.gross_amount_idr)} bruto · biaya {money(row.transfer_fee_idr)}</p><p className="text-sm font-black text-emerald-700">Transfer bersih: {money(row.net_amount_idr)}</p><p className="text-[11px] text-slate-400">{new Date(row.created_at).toLocaleString('id-ID')}</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold">{row.status}</span></div>
  {row.status==='pending'&&<div className="mt-3 space-y-2"><input value={notes[row.id]||''} onChange={e=>setNotes({...notes,[row.id]:e.target.value})} className="w-full rounded-xl border p-2 text-sm" placeholder="Catatan (wajib jika menolak)"/><div className="flex gap-2"><button disabled={busy===row.id} onClick={()=>void action(row.id,'approve')} className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50">Setujui</button><button disabled={busy===row.id} onClick={()=>void action(row.id,'reject')} className="rounded-full bg-rose-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50">Tolak</button></div></div>}
  {row.status==='approved'&&<div className="mt-3 space-y-2"><button disabled={revealing===row.id} onClick={()=>void revealBank(row.id)} className="rounded-full border border-emerald-600 px-4 py-2 text-xs font-bold text-emerald-700 disabled:opacity-50">{revealing===row.id?'Memuat rekening…':'Lihat rekening tujuan'}</button>{bankDetails[row.id]&&<p className="rounded-lg bg-amber-50 p-3 text-sm font-bold">Nomor rekening: {bankDetails[row.id]} <button onClick={()=>setBankDetails(current=>({...current,[row.id]:''}))} className="ml-2 text-xs font-normal underline">Sembunyikan</button></p>}<div className="flex flex-wrap gap-2"><input value={refs[row.id]||''} onChange={e=>setRefs({...refs,[row.id]:e.target.value})} className="min-w-0 flex-1 rounded-xl border p-2 text-sm" placeholder="Nomor referensi transfer"/><button disabled={busy===row.id} onClick={()=>void action(row.id,'mark-paid')} className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50">Tandai dibayar</button></div></div>}
  {row.admin_note&&<p className="mt-2 text-xs text-slate-600">Catatan: {row.admin_note}</p>}</article>)}</div>:<p className="py-5 text-center text-sm text-slate-500">Tidak ada pengajuan pada status ini.</p>}</section>
}
