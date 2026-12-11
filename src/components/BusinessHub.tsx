import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight, BookOpen, Building2, GraduationCap, Handshake, Loader2, ShieldCheck } from 'lucide-react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Course = { id: number; slug: string; title: string; description: string; category: string; level: string; duration_hours: number; price_idr: number }
type Enrollment = { id: number; user_id: number; student_name: string; student_email: string; course_id: number; course_title: string; course_price_idr: number; status: string; payment_reference: string; admin_note: string; created_at: string }
type PartnerApplication = { id: number; user_id: number; contact_name: string; contact_email: string; nib_number: string; business_entity_type: string; kbli_code: string; business_address: string; business_name: string; partner_type: string; product_categories: string; monthly_capacity_units: number; minimum_order_quantity: number; service_area: string; business_description: string; status: string; review_note: string }
type Partner = { id: number; business_name: string; partner_type: string; product_categories: string; monthly_capacity_units: number; minimum_order_quantity: number; service_area: string; business_description: string }
type Props = { role: string; authenticated: boolean; request: Requester; notify: (message: string) => void; onLogin: () => void }

const money = (value: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value)
const statusLabel: Record<string, string> = {
  pending_payment: 'Menunggu pembayaran',
  pending_review: 'Menunggu verifikasi pembayaran',
  active: 'Aktif',
  completed: 'Selesai',
  rejected: 'Ditolak',
  cancelled: 'Dibatalkan',
  approved: 'Mitra disetujui',
}
const partnerTypes = [
  ['supplier', 'Supplier / Produsen'],
  ['distributor', 'Distributor'],
  ['brand', 'Pemilik brand'],
  ['reseller', 'Reseller'],
  ['institutional_buyer', 'Pembeli institusi'],
]

export default function BusinessHub({ role, authenticated, request, notify, onLogin }: Props) {
  const [courses, setCourses] = useState<Course[]>([])
  const [enrollments, setEnrollments] = useState<Enrollment[]>([])
  const [partners, setPartners] = useState<Partner[]>([])
  const [myApplication, setMyApplication] = useState<PartnerApplication | null>(null)
  const [adminEnrollments, setAdminEnrollments] = useState<Enrollment[]>([])
  const [adminApplications, setAdminApplications] = useState<PartnerApplication[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [paymentRefs, setPaymentRefs] = useState<Record<number, string>>({})
  const [form, setForm] = useState({
    business_name: '',
    partner_type: 'supplier',
    product_categories: '',
    monthly_capacity_units: '0',
    minimum_order_quantity: '1',
    service_area: 'Bandung Raya',
    business_description: '',
  })

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [courseRows, partnerRows] = await Promise.all([
        request('/academy/courses', { headers: {} }),
        request('/b2b/partners', { headers: {} }),
      ])
      setCourses(courseRows)
      setPartners(partnerRows)
      if (authenticated) {
        const enrollmentRows = await request('/academy/enrollments/me')
        setEnrollments(enrollmentRows)
        try { setMyApplication(await request('/b2b/partner-applications/me')) }
        catch { setMyApplication(null) }
      } else {
        setEnrollments([])
        setMyApplication(null)
      }
      if (role === 'admin') {
        const [pendingCourses, pendingPartners] = await Promise.all([
          request('/admin/academy/enrollments'),
          request('/admin/b2b/partner-applications'),
        ])
        setAdminEnrollments(pendingCourses)
        setAdminApplications(pendingPartners)
      }
    } catch (error) {
      // Business Hub is an optional homepage section. Older production API
      // deployments may not yet expose its Academy/B2B listing routes; that
      // must not surface a blocking 404 banner over the marketplace or login.
      const message = error instanceof Error ? error.message : ''
      if (!/404/.test(message)) {
        notify(message || 'Data RAMEIN Business Hub belum dapat dimuat')
      }
      setCourses([])
      setPartners([])
      setEnrollments([])
      setMyApplication(null)
      setAdminEnrollments([])
      setAdminApplications([])
    } finally {
      setLoading(false)
    }
  }, [authenticated, role, request, notify])

  useEffect(() => { void refresh() }, [refresh])

  async function enroll(courseId: number) {
    if (!authenticated) { onLogin(); return }
    setBusy(true)
    try {
      await request(`/academy/courses/${courseId}/enroll`, { method: 'POST', body: JSON.stringify({}) })
      notify('Pendaftaran Academy dibuat. Lanjutkan pembayaran dan kirim referensinya untuk diverifikasi.')
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Pendaftaran kelas gagal') }
    finally { setBusy(false) }
  }

  async function submitPaymentReference(enrollment: Enrollment) {
    const reference = (paymentRefs[enrollment.id] || '').trim()
    if (reference.length < 4) { notify('Masukkan referensi pembayaran minimal 4 karakter.'); return }
    setBusy(true)
    try {
      await request(`/academy/enrollments/${enrollment.id}/payment-reference`, {
        method: 'POST',
        body: JSON.stringify({ payment_reference: reference }),
      })
      notify('Referensi pembayaran dikirim. Akses kelas aktif setelah verifikasi admin.')
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Referensi pembayaran gagal dikirim') }
    finally { setBusy(false) }
  }

  async function applyB2B(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    try {
      await request('/b2b/partner-applications', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          monthly_capacity_units: Number(form.monthly_capacity_units),
          minimum_order_quantity: Number(form.minimum_order_quantity),
        }),
      })
      notify('Pengajuan mitra B2B berhasil dikirim untuk verifikasi.')
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Pengajuan B2B gagal') }
    finally { setBusy(false) }
  }

  async function adminAction(path: string, note: string) {
    setBusy(true)
    try {
      await request(path, { method: 'POST', body: JSON.stringify({ note }) })
      notify('Status berhasil diperbarui.')
      await refresh()
    } catch (error) { notify(error instanceof Error ? error.message : 'Pembaruan status gagal') }
    finally { setBusy(false) }
  }

  return (
    <section id="ramein-business-hub" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-12 sm:px-6 lg:px-8">
      <div className="overflow-hidden rounded-3xl bg-gradient-to-br from-[#183B59] via-[#205B58] to-[#287B60] p-6 text-white sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-black uppercase tracking-[.2em] text-lime-200">RAMEIN Business Network</p>
            <h2 className="mt-2 text-3xl font-black sm:text-4xl">Belajar. Terhubung. Bertumbuh.</h2>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-white/80">Satu ekosistem untuk meningkatkan kesiapan UMKM, mengikuti Academy, dan membangun kemitraan perdagangan B2B.</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4"><Building2 size={38}/></div>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-2xl bg-white/10 p-4"><BookOpen/><p className="mt-2 font-bold">RAMEIN Academy</p><p className="mt-1 text-xs text-white/75">Pelatihan bisnis berbayar</p></div>
          <div className="rounded-2xl bg-white/10 p-4"><ShieldCheck/><p className="mt-2 font-bold">Verified Business</p><p className="mt-1 text-xs text-white/75">NIB dan profil usaha terverifikasi</p></div>
          <div className="rounded-2xl bg-white/10 p-4"><Handshake/><p className="mt-2 font-bold">B2B Partnership</p><p className="mt-1 text-xs text-white/75">Jaringan supplier, reseller, dan buyer</p></div>
        </div>
      </div>

      <div className="mt-10 flex flex-wrap items-end justify-between gap-3">
        <div><p className="text-xs font-black uppercase tracking-widest text-mai-green">Learn & qualify</p><h3 className="mt-1 text-2xl font-black text-mai-forest">RAMEIN Academy</h3><p className="mt-1 text-sm text-slate-500">Kelas berbayar untuk mempersiapkan UMKM masuk ke jaringan perdagangan B2B.</p></div>
        <span className="rounded-full bg-lime-100 px-3 py-1.5 text-xs font-bold text-mai-forest">Powered by MAI Academy</span>
      </div>
      {loading ? <div className="flex items-center gap-2 py-8 text-sm text-slate-500"><Loader2 className="animate-spin" size={17}/> Memuat program...</div> : courses.length ? (
        <div className="mt-5 grid gap-4 md:grid-cols-3">
          {courses.map(course => {
            const enrollment = enrollments.find(item => item.course_id === course.id)
            return <article key={course.id} className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-2"><span className="rounded-full bg-lime-50 px-3 py-1 text-[10px] font-black uppercase text-mai-green">{course.category}</span><span className="text-xs text-slate-400">{course.duration_hours} jam</span></div>
              <h4 className="mt-4 text-lg font-black text-mai-forest">{course.title}</h4>
              <p className="mt-2 flex-1 text-sm leading-6 text-slate-600">{course.description}</p>
              <div className="mt-4 flex items-center justify-between"><strong className="text-lg text-mai-green">{money(course.price_idr)}</strong><span className="text-xs capitalize text-slate-400">{course.level}</span></div>
              {enrollment ? <div className="mt-4 rounded-xl bg-slate-50 p-3">
                <p className="text-xs font-bold text-mai-forest">Status: {statusLabel[enrollment.status] || enrollment.status}</p>
                {enrollment.status === 'pending_payment' && <div className="mt-2 space-y-2"><p className="text-[11px] leading-4 text-slate-500">Minta instruksi pembayaran dari admin RAMEIN. Akses kelas baru aktif setelah pembayaran diperiksa.</p><input value={paymentRefs[enrollment.id] || ''} onChange={e => setPaymentRefs(v => ({...v, [enrollment.id]: e.target.value}))} placeholder="Referensi pembayaran" className="w-full rounded-lg border px-3 py-2 text-xs"/><button disabled={busy} onClick={() => void submitPaymentReference(enrollment)} className="w-full rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Kirim referensi</button></div>}
                {enrollment.admin_note && <p className="mt-1 text-xs text-slate-500">{enrollment.admin_note}</p>}
              </div> : <button disabled={busy} onClick={() => void enroll(course.id)} className="mt-4 inline-flex items-center justify-center gap-2 rounded-full bg-mai-forest px-4 py-3 text-sm font-bold text-white disabled:opacity-50">Daftar kelas <ArrowRight size={16}/></button>}
            </article>
          })}
        </div>
      ) : <div className="mt-5 rounded-2xl border border-dashed p-6 text-sm text-slate-500">Program Academy sedang disiapkan.</div>}

      {authenticated && <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border bg-white p-5">
          <div className="flex items-center gap-2"><GraduationCap className="text-mai-green"/><h3 className="font-black text-mai-forest">Pendaftaran kelas saya</h3></div>
          {enrollments.length ? <div className="mt-4 space-y-3">{enrollments.map(item => <div key={item.id} className="rounded-xl bg-slate-50 p-3"><div className="flex justify-between gap-2"><p className="text-sm font-bold">{item.course_title}</p><span className="text-xs font-bold text-mai-green">{statusLabel[item.status] || item.status}</span></div><p className="mt-1 text-xs text-slate-500">{money(item.course_price_idr)}</p></div>)}</div> : <p className="mt-3 text-sm text-slate-500">Belum ada kelas yang diikuti.</p>}
        </div>
        <div className="rounded-2xl border bg-white p-5">
          <div className="flex items-center gap-2"><Handshake className="text-mai-green"/><h3 className="font-black text-mai-forest">Pengajuan mitra B2B</h3></div>
          {myApplication ? <div className="mt-4 rounded-xl bg-slate-50 p-4"><p className="font-bold text-mai-forest">{myApplication.business_name}</p><p className="mt-1 text-xs text-slate-600">{myApplication.partner_type} · {myApplication.product_categories}</p><p className="mt-2 text-xs font-bold text-mai-green">Status: {statusLabel[myApplication.status] || myApplication.status}</p>{myApplication.review_note && <p className="mt-1 text-xs text-slate-500">{myApplication.review_note}</p>}</div> : role === 'seller' ? <form onSubmit={applyB2B} className="mt-4 space-y-3">
            <p className="text-xs leading-5 text-slate-500">Pengajuan hanya dapat dilakukan seller dengan NIB dan profil legalitas yang sudah diverifikasi admin.</p>
            <input required minLength={2} value={form.business_name} onChange={e => setForm({...form,business_name:e.target.value})} placeholder="Nama usaha" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>
            <select value={form.partner_type} onChange={e => setForm({...form,partner_type:e.target.value})} className="w-full rounded-xl border bg-white px-3 py-2.5 text-sm">{partnerTypes.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select>
            <input required minLength={2} value={form.product_categories} onChange={e => setForm({...form,product_categories:e.target.value})} placeholder="Kategori produk / kebutuhan pengadaan" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>
            <div className="grid grid-cols-2 gap-2"><input type="number" min="0" value={form.monthly_capacity_units} onChange={e => setForm({...form,monthly_capacity_units:e.target.value})} placeholder="Kapasitas / bulan" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input type="number" min="0" value={form.minimum_order_quantity} onChange={e => setForm({...form,minimum_order_quantity:e.target.value})} placeholder="MOQ" className="w-full rounded-xl border px-3 py-2.5 text-sm"/></div>
            <input value={form.service_area} onChange={e => setForm({...form,service_area:e.target.value})} placeholder="Wilayah layanan" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>
            <textarea value={form.business_description} onChange={e => setForm({...form,business_description:e.target.value})} placeholder="Deskripsi usaha dan kemampuan suplai" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>
            <button disabled={busy} className="w-full rounded-full bg-mai-forest py-3 text-sm font-bold text-white">Ajukan kemitraan B2B</button>
          </form> : <p className="mt-3 text-sm text-slate-500">Untuk mengajukan kemitraan, akun harus menjadi seller aktif dan memiliki NIB terverifikasi.</p>}
        </div>
      </div>}

      <div className="mt-10">
        <h3 className="text-xl font-black text-mai-forest">Jaringan mitra terverifikasi</h3>
        <p className="mt-1 text-sm text-slate-500">Daftar mitra yang telah disetujui melalui proses pemeriksaan RAMEIN.</p>
        {partners.length ? <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{partners.map(partner => <article key={partner.id} className="rounded-2xl border bg-white p-4"><div className="flex items-center gap-2"><ShieldCheck size={18} className="text-mai-green"/><strong className="text-sm text-mai-forest">{partner.business_name}</strong></div><p className="mt-2 text-xs capitalize text-slate-500">{partner.partner_type} · {partner.product_categories}</p><p className="mt-1 text-xs text-slate-500">MOQ {partner.minimum_order_quantity} · Kapasitas/bulan {partner.monthly_capacity_units || 'Belum dicantumkan'}</p><p className="mt-1 text-xs text-slate-500">{partner.service_area}</p></article>)}</div> : <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500">Mitra terverifikasi akan tampil setelah proses persetujuan admin.</p>}
      </div>

      {role === 'admin' && <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border bg-white p-5"><h3 className="font-black text-mai-forest">Review pembayaran Academy</h3>{adminEnrollments.filter(item => item.status === 'pending_review').length ? adminEnrollments.filter(item => item.status === 'pending_review').map(item => <div key={item.id} className="mt-3 rounded-xl bg-slate-50 p-3"><p className="text-sm font-bold">{item.course_title}</p><p className="mt-1 text-xs text-slate-600">{item.student_name} · {item.student_email}</p><p className="mt-1 text-xs text-slate-500">Peserta #{item.user_id} · Referensi: {item.payment_reference}</p><button disabled={busy} onClick={() => void adminAction(`/admin/academy/enrollments/${item.id}/activate`, 'Pembayaran telah diperiksa admin')} className="mt-2 rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Verifikasi & aktifkan kelas</button><button disabled={busy} onClick={() => void adminAction(`/admin/academy/enrollments/${item.id}/reject`, 'Pembayaran belum dapat diverifikasi')} className="ml-2 mt-2 rounded-full border px-3 py-2 text-xs font-bold text-rose-600">Tolak</button></div>) : <p className="mt-3 text-sm text-slate-500">Tidak ada pembayaran menunggu verifikasi.</p>}</div>
        <div className="rounded-2xl border bg-white p-5"><h3 className="font-black text-mai-forest">Review mitra B2B</h3>{adminApplications.filter(item => item.status === 'pending_review').length ? adminApplications.filter(item => item.status === 'pending_review').map(item => <div key={item.id} className="mt-3 rounded-xl bg-slate-50 p-3"><p className="text-sm font-bold">{item.business_name}</p><p className="mt-1 text-xs text-slate-600">{item.contact_name} · {item.contact_email}</p><p className="mt-1 text-xs text-slate-500">{item.partner_type} · {item.product_categories}</p><p className="mt-1 text-xs text-slate-500">NIB {item.nib_number} · {item.business_entity_type} · KBLI {item.kbli_code}</p><p className="mt-1 text-xs text-slate-500">{item.business_address}</p><button disabled={busy} onClick={() => void adminAction(`/admin/b2b/partner-applications/${item.id}/approve`, 'Legalitas dan profil usaha diperiksa admin')} className="mt-2 rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Setujui mitra</button><button disabled={busy} onClick={() => void adminAction(`/admin/b2b/partner-applications/${item.id}/reject`, 'Persyaratan kemitraan belum terpenuhi')} className="ml-2 mt-2 rounded-full border px-3 py-2 text-xs font-bold text-rose-600">Tolak</button></div>) : <p className="mt-3 text-sm text-slate-500">Tidak ada pengajuan mitra menunggu review.</p>}</div>
      </div>}
    </section>
  )
}
