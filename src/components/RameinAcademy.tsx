import { useCallback, useEffect, useState } from 'react'
import { BookOpen, CheckCircle2, Clock3, GraduationCap, ShieldCheck, X } from 'lucide-react'

type Course = { id: number; slug: string; title: string; description: string; category: string; level: string; duration_hours: number; price_idr: number }
type Enrollment = { id: number; user_id?: number; student_name?: string; student_email?: string; course_id: number; course_title?: string; title?: string; status: string; payment_reference: string; admin_note: string; created_at: string }

const rupiah = (value: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value)
const statusLabel: Record<string, string> = { pending_payment: 'Menunggu pembayaran', pending_review: 'Menunggu verifikasi', active: 'Aktif', completed: 'Selesai', rejected: 'Ditolak', cancelled: 'Dibatalkan' }

export default function RameinAcademy({ request, notify, onClose, role }: { request: (path: string, options?: RequestInit) => Promise<unknown>; notify: (message: string) => void; onClose: () => void; role?: string }) {
  const [courses, setCourses] = useState<Course[]>([])
  const [mine, setMine] = useState<Enrollment[]>([])
  const [queue, setQueue] = useState<Enrollment[]>([])
  const [references, setReferences] = useState<Record<number, string>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    setError('')
    // The public course catalog must not be hidden by a separate session or
    // enrollment failure. Load each resource independently and report the
    // specific part that could not be reached.
    try {
      const catalog = await request('/academy/courses', { headers: {} }) as Course[]
      setCourses(Array.isArray(catalog) ? catalog : [])
    } catch (e) {
      setCourses([])
      setError(e instanceof Error ? `Katalog kelas gagal dimuat: ${e.message}` : 'Katalog kelas gagal dimuat.')
    }

    try {
      const enrollments = await request('/academy/enrollments/me') as Enrollment[]
      setMine(Array.isArray(enrollments) ? enrollments : [])
    } catch (e) {
      setMine([])
      setError(previous => [previous, e instanceof Error ? `Status pendaftaran tidak dapat dimuat: ${e.message}` : 'Status pendaftaran tidak dapat dimuat.'].filter(Boolean).join(' '))
    }

    if (role === 'admin') {
      try {
        const adminQueue = await request('/admin/academy/enrollments') as Enrollment[]
        setQueue(Array.isArray(adminQueue) ? adminQueue : [])
      } catch (e) {
        setQueue([])
        setError(previous => [previous, e instanceof Error ? `Antrean verifikasi admin gagal dimuat: ${e.message}` : 'Antrean verifikasi admin gagal dimuat.'].filter(Boolean).join(' '))
      }
    } else {
      setQueue([])
    }
  }, [request, role])

  useEffect(() => { void refresh() }, [refresh])

  const enroll = async (course: Course) => {
    setBusy(true)
    try {
      await request(`/academy/courses/${course.id}/enroll`, { method: 'POST' })
      notify(`Pendaftaran ${course.title} dibuat. Silakan kirim referensi pembayaran setelah transfer.`)
      await refresh()
    } catch (e) { notify(e instanceof Error ? e.message : 'Pendaftaran gagal.') }
    finally { setBusy(false) }
  }

  const submitReference = async (item: Enrollment) => {
    const reference = (references[item.id] || '').trim()
    if (!reference) { notify('Isi nomor referensi pembayaran terlebih dahulu.'); return }
    setBusy(true)
    try {
      await request(`/academy/enrollments/${item.id}/payment-reference`, { method: 'POST', body: JSON.stringify({ payment_reference: reference }) })
      notify('Referensi pembayaran dikirim untuk pemeriksaan admin.')
      await refresh()
    } catch (e) { notify(e instanceof Error ? e.message : 'Pengiriman referensi gagal.') }
    finally { setBusy(false) }
  }

  const review = async (item: Enrollment, action: 'activate' | 'reject') => {
    const note = window.prompt(action === 'activate' ? 'Catatan verifikasi pembayaran:' : 'Alasan penolakan:')
    if (note === null) return
    setBusy(true)
    try {
      await request(`/admin/academy/enrollments/${item.id}/${action}`, { method: 'POST', body: JSON.stringify({ note }) })
      notify(action === 'activate' ? 'Pendaftaran diaktifkan.' : 'Pendaftaran ditolak.')
      await refresh()
    } catch (e) { notify(e instanceof Error ? e.message : 'Review gagal.') }
    finally { setBusy(false) }
  }

  return <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-950/50 p-3 sm:p-6">
    <section className="mx-auto my-4 max-w-5xl overflow-hidden rounded-3xl bg-[#fffaf2] shadow-2xl">
      <header className="flex items-center justify-between bg-gradient-to-r from-emerald-900 to-teal-700 px-5 py-5 text-white sm:px-8">
        <div className="flex items-center gap-3"><div className="rounded-2xl bg-white/15 p-3"><GraduationCap size={27}/></div><div><p className="text-xs font-bold uppercase tracking-[.2em] text-emerald-100">Belajar & bertumbuh</p><h2 className="text-2xl font-black">RAMEIN Academy</h2></div></div>
        <button onClick={onClose} aria-label="Tutup Academy" className="rounded-full bg-white/15 p-2"><X/></button>
      </header>
      <div className="space-y-7 p-4 sm:p-8">
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4"><p className="font-bold text-emerald-950">Belajar praktis untuk UMKM dan pelaku usaha</p><p className="mt-1 text-sm text-slate-600">Pilih kelas, lakukan pembayaran sesuai instruksi admin, lalu kirim referensi transaksi untuk diverifikasi.</p></div>
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <section><div className="mb-4 flex items-center gap-2"><BookOpen className="text-emerald-800"/><h3 className="text-lg font-black text-emerald-950">Katalog kelas</h3></div>
          {courses.length ? <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{courses.map(course => {
            const enrollment = mine.find(item => item.course_id === course.id)
            return <article key={course.id} className="flex flex-col rounded-2xl border border-orange-100 bg-white p-4 shadow-sm"><div className="mb-3 flex items-center justify-between"><span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800">{course.category}</span><span className="text-xs text-slate-500">{course.level}</span></div><h4 className="text-base font-black text-slate-900">{course.title}</h4><p className="mt-2 flex-1 text-sm leading-6 text-slate-600">{course.description}</p><div className="mt-4 flex items-center gap-2 text-xs text-slate-500"><Clock3 size={14}/> {course.duration_hours} jam</div><p className="mt-2 text-lg font-black text-emerald-800">{rupiah(course.price_idr)}</p>{enrollment ? <span className="mt-3 rounded-xl bg-slate-100 px-3 py-2 text-center text-xs font-bold text-slate-700">{statusLabel[enrollment.status] || enrollment.status}</span> : <button disabled={busy} onClick={() => void enroll(course)} className="mt-3 rounded-full bg-emerald-900 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50">Daftar kelas</button>}</article>
          })}</div> : <p className="rounded-xl border border-dashed p-6 text-center text-sm text-slate-500">Belum ada kelas yang dipublikasikan.</p>}
        </section>
        <section><div className="mb-3 flex items-center gap-2"><CheckCircle2 className="text-emerald-800"/><h3 className="text-lg font-black text-emerald-950">Kelas saya</h3></div>
          {mine.length ? <div className="space-y-3">{mine.map(item => <article key={item.id} className="rounded-2xl border bg-white p-4"><div className="flex flex-wrap items-center justify-between gap-2"><p className="font-bold">{item.course_title || item.title || `Kelas #${item.course_id}`}</p><span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-bold">{statusLabel[item.status] || item.status}</span></div>{item.status === 'pending_payment' && <div className="mt-3 flex flex-col gap-2 sm:flex-row"><input value={references[item.id] || ''} onChange={e => setReferences(v => ({...v,[item.id]:e.target.value}))} placeholder="Nomor referensi transfer" className="min-w-0 flex-1 rounded-xl border px-3 py-2 text-sm"/><button disabled={busy} onClick={() => void submitReference(item)} className="rounded-full bg-emerald-900 px-4 py-2 text-sm font-bold text-white">Kirim referensi</button></div>}{item.admin_note && <p className="mt-2 text-xs text-slate-500">Catatan admin: {item.admin_note}</p>}</article>)}</div> : <p className="rounded-xl bg-white p-4 text-sm text-slate-500">Kamu belum mendaftar kelas.</p>}
        </section>
        {role === 'admin' && <section><div className="mb-3 flex items-center gap-2"><ShieldCheck className="text-emerald-800"/><h3 className="text-lg font-black text-emerald-950">Verifikasi pendaftaran</h3></div>{queue.length ? <div className="space-y-3">{queue.map(item => <article key={item.id} className="rounded-2xl border bg-white p-4"><p className="font-bold">{item.student_name} · {item.course_title}</p><p className="text-xs text-slate-500">{item.student_email} · {item.payment_reference || 'Belum ada referensi'}</p><p className="mt-1 text-xs font-bold">{statusLabel[item.status] || item.status}</p>{item.status === 'pending_review' && <div className="mt-3 flex gap-2"><button disabled={busy} onClick={() => void review(item,'activate')} className="rounded-full bg-emerald-800 px-4 py-2 text-xs font-bold text-white">Aktifkan</button><button disabled={busy} onClick={() => void review(item,'reject')} className="rounded-full border border-red-200 px-4 py-2 text-xs font-bold text-red-700">Tolak</button></div>}</article>)}</div> : <p className="rounded-xl bg-white p-4 text-sm text-slate-500">Belum ada pendaftaran.</p>}</section>}
      </div>
    </section>
  </div>
}
