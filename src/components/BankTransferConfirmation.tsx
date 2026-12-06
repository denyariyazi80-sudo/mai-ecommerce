import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Submission = { id: number; status: string; payer_name: string; transfer_reference: string; review_note: string }
type Props = { orderNumber: string; amount: number; request: Requester; notify: (message: string) => void }

export default function BankTransferConfirmation({ orderNumber, amount, request, notify }: Props) {
  const [submission, setSubmission] = useState<Submission | null>(null)
  const [payerName, setPayerName] = useState('')
  const [reference, setReference] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let active = true
    request(`/orders/${encodeURIComponent(orderNumber)}/payment-submission`)
      .then((data: Submission | null) => {
        if (!active) return
        setSubmission(data)
        if (data) { setPayerName(data.payer_name); setReference(data.transfer_reference) }
      })
      .catch(() => { if (active) notify('Informasi konfirmasi transfer belum dapat dimuat.') })
    return () => { active = false }
  }, [orderNumber, request, notify])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    try {
      const data = await request(`/orders/${encodeURIComponent(orderNumber)}/payment-submission`, {
        method: 'POST',
        body: JSON.stringify({ amount_idr: amount, payer_name: payerName, transfer_reference: reference }),
      })
      setSubmission(data)
      notify('Konfirmasi transfer dikirim dan menunggu pemeriksaan admin.')
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Konfirmasi transfer gagal dikirim.')
    } finally { setLoading(false) }
  }

  if (submission?.status === 'pending_review') return <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3"><p className="text-sm font-bold text-amber-800">Konfirmasi transfer menunggu verifikasi</p><p className="mt-1 text-xs text-slate-600">Referensi: {submission.transfer_reference} · Pengirim: {submission.payer_name}</p></div>
  if (submission?.status === 'verified') return <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-bold text-emerald-800">Transfer telah diverifikasi admin.</div>

  return <form onSubmit={submit} className="mt-3 space-y-2 rounded-xl border border-orange-200 bg-orange-50 p-3">
    <p className="text-sm font-bold text-mai-forest">Konfirmasi transfer bank</p>
    <p className="text-xs text-slate-600">Transfer tepat {new Intl.NumberFormat('id-ID',{style:'currency',currency:'IDR',maximumFractionDigits:0}).format(amount)} ke rekening resmi RAMEIN yang diinformasikan admin. Masukkan nama pengirim dan nomor referensi. Jangan pernah mengirim PIN atau OTP.</p>
    {submission?.status === 'rejected' && <p className="text-xs font-semibold text-red-700">Konfirmasi sebelumnya ditolak: {submission.review_note || 'Silakan periksa kembali data transfer.'}</p>}
    <input required minLength={2} maxLength={120} value={payerName} onChange={e => setPayerName(e.target.value)} placeholder="Nama pengirim sesuai rekening" className="w-full rounded-lg border bg-white px-3 py-2 text-xs"/>
    <input required minLength={5} maxLength={80} value={reference} onChange={e => setReference(e.target.value)} placeholder="Nomor referensi / berita transfer" className="w-full rounded-lg border bg-white px-3 py-2 text-xs"/>
    <button disabled={loading} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white disabled:opacity-50">{loading ? 'Mengirim...' : 'Kirim konfirmasi transfer'}</button>
  </form>
}
