import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import type { ReactNode } from 'react'

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Props = { role: string; request: Requester; notify: (message: string) => void }
type StoreInfo = { id: number; name: string; slug: string; description: string; status: string }
type Product = { id: number; name: string; slug: string; description?: string; image_url?: string | null; category_name: string; price_idr: number; stock_quantity: number; status: string }
type SellerOrder = { seller_order_id: number; order_number: string; status: string; total_amount_idr: number; payment_method: string; payment_status: string; courier_name?: string | null; tracking_number?: string | null; items: { product_name: string; quantity: number }[] }
type Application = { id: number; business_name: string; contact_phone: string; description: string; status: string; store_name?: string; product_categories?: string; mall_opt_in?: boolean; homepage_ads_opt_in?: boolean; game_promotion_opt_in?: boolean; event_interests?: string; legal_status?: string; nib_number?: string | null }
type LegalProfile = { id: number; nib_number: string; business_entity_type: string; kbli_code: string; business_address: string; legal_status: string }
type PayoutBankAccount = { id: number; bank_code: string; bank_name: string; account_holder_name: string; masked_account_number: string; verification_status: string; verification_note?: string | null }
type WalletData = { available_balance_idr: number; pending_balance_idr: number; reserved_balance_idr: number; recovery_due_balance_idr: number; withdrawal_minimum_idr: number; payout_available: boolean }
type WalletEntry = { id: number; entry_type: string; balance_bucket: string; amount_idr: number; source_type: string; source_id: string; description: string; created_at: string }
type PayoutRequest = { id: number; amount_idr: number; status: string; bank_name: string; masked_account_number: string; seller_note?: string | null; admin_note?: string | null; created_at: string }
type AdminUser = { id: number; full_name: string; username: string; email: string; phone: string; role: string; status: string; created_at: string; store_name?: string | null; seller_application_status?: string | null }
type AdminSummary = { users_total: number; buyers_total: number; sellers_total: number; seller_applications_pending: number; stores_active: number; products_total: number; products_active: number; orders_total: number; orders_pending: number; orders_cancelled: number; gross_order_value_idr: number }
type AdminOrder = { order_number: string; user_id: number; status: string; payment_status: string; payment_method: string; total_amount_idr: number; created_at: string; seller_orders: { store_id: number; status: string; total_amount_idr: number }[] }
type AccountingSummary = { totals: { gross_amount_idr: number; marketplace_fee_idr: number; seller_net_idr: number }; entries: { id: number; order_id: number; seller_order_id: number; seller_user_id: number; payment_method: string; gross_amount_idr: number; marketplace_fee_idr: number; seller_net_idr: number; settlement_status: string }[] }
type PaymentOperations = {
  provider: string; settlement_model: string; external_escrow_enabled: boolean
  ledger: { gross_sales_idr: number; marketplace_fee_idr: number; seller_net_idr: number; held: { entry_count: number; gross_amount_idr: number; marketplace_fee_idr: number; seller_net_idr: number }; released: { entry_count: number; seller_net_idr: number } }
  seller_wallets: { pending_balance_idr: number; available_balance_idr: number; reserved_balance_idr: number; recovery_due_balance_idr: number }
  payout_queue: Record<string, { count: number; amount_idr: number }>
  manual_review: { bank_transfer: { pending_count: number; pending_amount_idr: number }; cod_remittance: { pending_count: number; pending_amount_idr: number } }
}
type CodRemittance = { id: number; seller_order_id: number; order_number: string; store_id: number; amount_idr: number; courier_name: string; courier_reference: string; status: string; review_note: string }
type PaymentSubmission = { id: number; order_number: string; buyer_user_id: number; amount_idr: number; payer_name: string; transfer_reference: string; status: string; review_note: string; created_at: string; reviewed_at?: string | null }
type OrderCase = { id: number; order_number: string; buyer_user_id: number; case_type: string; reason: string; evidence_url: string; status: string; seller_response: string; admin_note: string }
type RefundRequest = { id: number; order_number: string; amount_idr: number; reason: string; status: 'pending_review' | 'approved_pending_provider' | 'rejected' | 'refunded'; admin_note: string; refund_reference: string; created_at: string }
const money = (value: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value)
const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

export default function RoleDashboard({ role, request, notify }: Props) {
  const [activeModule, setActiveModule] = useState('overview')
  useEffect(() => { setActiveModule('overview') }, [role])

  // Account-center shortcuts use hash links. Switch the role dashboard module
  // before the browser tries to scroll to a section that is hidden by the
  // current module filter; otherwise those visible shortcuts appear inactive.
  useEffect(() => {
    const moduleByHash: Record<string, string> = {
      'admin-overview': 'overview',
      'ramein-admin-users': 'overview',
      'admin-users': 'users',
      'admin-orders': 'orders',
      'admin-cases': 'cases',
      'admin-payment-core': 'payments',
      'admin-ledger': 'payments',
      'admin-bank-transfer': 'payments',
      'admin-cod': 'payments',
      'admin-nib': 'sellers',
      'admin-seller-applications': 'sellers',
      'admin-payouts': 'payouts',
      'admin-bank-accounts': 'payouts',
      'admin-seller-programs': 'promotions',
      'seller-products': 'products',
      'seller-product-list': 'products',
      'seller-orders': 'orders',
      'seller-cases': 'cases',
      'seller-wallet': 'wallet',
      'seller-bank-account': 'wallet',
      'seller-programs': 'promotions',
      'account-ads': 'promotions',
    }
    const syncModuleFromHash = () => {
      const target = decodeURIComponent(window.location.hash.slice(1))
      const module = moduleByHash[target]
      if (module) setActiveModule(module)
    }
    syncModuleFromHash()
    window.addEventListener('hashchange', syncModuleFromHash)
    return () => window.removeEventListener('hashchange', syncModuleFromHash)
  }, [role])
  const [products, setProducts] = useState<Product[]>([])
  const [store, setStore] = useState<StoreInfo | null>(null)
  const [sellerApplication, setSellerApplication] = useState<Application | null>(null)
  const [programPreferences, setProgramPreferences] = useState({ mall_opt_in: false, homepage_ads_opt_in: false, game_promotion_opt_in: false, event_interests: [] as string[] })
  const [storeForm, setStoreForm] = useState({ name: '', slug: '', description: '' })
  const [sellerOrders, setSellerOrders] = useState<SellerOrder[]>([])
  const [shipmentDrafts, setShipmentDrafts] = useState<Record<number, { courier_name: string; tracking_number: string }>>({})
  const [applications, setApplications] = useState<Application[]>([])
  const [sellerProgramInterests, setSellerProgramInterests] = useState<Application[]>([])
  const [legalProfiles, setLegalProfiles] = useState<LegalProfile[]>([])
  const [payoutBankAccount, setPayoutBankAccount] = useState<PayoutBankAccount | null>(null)
  const [pendingBankAccounts, setPendingBankAccounts] = useState<PayoutBankAccount[]>([])
  const [wallet, setWallet] = useState<WalletData | null>(null)
  const [walletLedger, setWalletLedger] = useState<WalletEntry[]>([])
  const [payoutRequests, setPayoutRequests] = useState<PayoutRequest[]>([])
  const [pendingPayoutRequests, setPendingPayoutRequests] = useState<PayoutRequest[]>([])
  const [adminSummary, setAdminSummary] = useState<AdminSummary | null>(null)
  const [adminUsers, setAdminUsers] = useState<AdminUser[]>([])
  const [adminUserQuery, setAdminUserQuery] = useState('')
  const [adminUserRole, setAdminUserRole] = useState('all')
  const [adminUserOffset, setAdminUserOffset] = useState(0)
  const [adminUsersHasMore, setAdminUsersHasMore] = useState(false)
  const [adminUsersLoading, setAdminUsersLoading] = useState(false)
  const [adminOrders, setAdminOrders] = useState<AdminOrder[]>([])
  const [paymentSubmissions, setPaymentSubmissions] = useState<PaymentSubmission[]>([])
  const [orderCases, setOrderCases] = useState<OrderCase[]>([])
  const [refundRequests, setRefundRequests] = useState<RefundRequest[]>([])
  const [sellerCases, setSellerCases] = useState<OrderCase[]>([])
  const [codRemittances, setCodRemittances] = useState<CodRemittance[]>([])
  const [accounting, setAccounting] = useState<AccountingSummary | null>(null)
  const [paymentOperations, setPaymentOperations] = useState<PaymentOperations | null>(null)
  const [codReferences, setCodReferences] = useState<Record<number, string>>({})
  const [sellerCodRemittances, setSellerCodRemittances] = useState<Record<number, CodRemittance | null>>({})
  const [adminOrderFilter, setAdminOrderFilter] = useState('all')
  const [payoutAmount, setPayoutAmount] = useState('')
  const [bankForm, setBankForm] = useState({ bank_code: 'BCA', bank_name: 'Bank Central Asia', account_holder_name: '', account_number: '' })
  const [form, setForm] = useState({ name: '', slug: '', description: '', image_url: '', category_name: 'Fashion', price_idr: '', stock_quantity: '' })
  const [editingProductId, setEditingProductId] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [moderatingId, setModeratingId] = useState<number | null>(null)
  const refresh = useCallback(async () => {
    if (role === 'seller') {
      const [storeData, bankData, walletData, ledgerData, payoutData, applicationData, caseRows] = await Promise.all([
        request('/seller/stores/me').catch(() => null),
        request('/seller/payout-bank-account').catch(() => null),
        request('/seller/wallet').catch(() => null),
        request('/seller/wallet/ledger').catch(() => []),
        request('/seller/payout-requests').catch(() => []),
        request('/seller/applications/me').catch(() => null),
        request('/seller/order-cases').catch(() => []),
      ])
      setStore(storeData); setPayoutBankAccount(bankData); setWallet(walletData); setWalletLedger(asArray<WalletEntry>(ledgerData)); setPayoutRequests(asArray<PayoutRequest>(payoutData)); setSellerApplication(applicationData); setSellerCases(asArray<OrderCase>(caseRows)); if (applicationData) setProgramPreferences({ mall_opt_in: applicationData.mall_opt_in, homepage_ads_opt_in: applicationData.homepage_ads_opt_in, game_promotion_opt_in: applicationData.game_promotion_opt_in, event_interests: applicationData.event_interests ? applicationData.event_interests.split(',').map((v: string) => v.trim()).filter(Boolean) : [] })
      if (storeData) {
        const [p, o] = await Promise.all([request('/seller/products'), request('/seller/orders')])
        setProducts(asArray<Product>(p)); setSellerOrders(asArray<SellerOrder>(o))
        const codRows = await Promise.all(asArray<SellerOrder>(o).filter((item: SellerOrder) => item.payment_method === 'cod').map((item: SellerOrder) => request(`/seller/orders/${item.seller_order_id}/cod-remittance`).catch(() => null)))
        setSellerCodRemittances(Object.fromEntries(asArray<SellerOrder>(o).filter((item: SellerOrder) => item.payment_method === 'cod').map((item: SellerOrder, i: number) => [item.seller_order_id, codRows[i]])))
      } else { setProducts([]); setSellerOrders([]) }
    } else if (role === 'admin') {
      // Load admin panels independently: one unavailable module must not blank
      // every other panel. Keep summary null when its endpoint fails so the UI
      // can show "unavailable" rather than misleading zero balances/counts.
      const [applicationData, legalData, bankData, payoutData, programInterestData, summaryData, orderData, paymentData, codData, accountingData, paymentOperationsData, caseData, pendingRefundData, approvedRefundData, userData] = await Promise.all([
        request('/admin/seller-applications?application_status=pending').catch(() => []),
        request('/admin/seller-legal-profiles?legal_status=pending_review').catch(() => []),
        request('/admin/payout-bank-accounts?verification_status=pending_review').catch(() => []),
        request('/admin/payout-requests?request_status=pending_review').catch(() => []),
        request('/admin/seller-program-interests').catch(() => []),
        request('/admin/dashboard/summary').catch(() => null),
        request('/admin/orders?limit=100').catch(() => []),
        request('/admin/payment-submissions?submission_status=pending_review').catch(() => []),
        request('/admin/cod-remittances?submission_status=pending_review').catch(() => []),
        request('/admin/marketplace-ledger').catch(() => null),
        request('/admin/payment-operations').catch(() => null),
        request('/admin/order-cases?case_status=open').catch(() => []),
        request('/admin/refund-requests?request_status=pending_review').catch(() => []),
        request('/admin/refund-requests?request_status=approved_pending_provider').catch(() => []),
        request('/admin/users?limit=100&offset=0').catch(() => []),
      ])
      setApplications(asArray<Application>(applicationData)); setLegalProfiles(asArray<LegalProfile>(legalData)); setPendingBankAccounts(asArray<PayoutBankAccount>(bankData)); setPendingPayoutRequests(asArray<PayoutRequest>(payoutData)); setSellerProgramInterests(asArray<Application>(programInterestData)); setAdminSummary(summaryData); setAdminOrders(asArray<AdminOrder>(orderData)); setPaymentSubmissions(asArray<PaymentSubmission>(paymentData)); setCodRemittances(asArray<CodRemittance>(codData)); setAccounting(accountingData); setPaymentOperations(paymentOperationsData); setOrderCases(asArray<OrderCase>(caseData)); setRefundRequests([...asArray<RefundRequest>(pendingRefundData), ...asArray<RefundRequest>(approvedRefundData)]); setAdminUsers(asArray<AdminUser>(userData)); setAdminUserOffset(0); setAdminUsersHasMore(asArray<AdminUser>(userData).length === 100)
    }
  }, [request, role])
  const loadAdminUsers = useCallback(async (nextOffset = 0) => {
    setAdminUsersLoading(true)
    try {
      const params = new URLSearchParams({ limit: '100', offset: String(nextOffset) })
      if (adminUserRole !== 'all') params.set('role', adminUserRole)
      if (adminUserQuery.trim()) params.set('q', adminUserQuery.trim())
      const users = asArray<AdminUser>(await request('/admin/users?' + params.toString()))
      setAdminUsers(users); setAdminUserOffset(nextOffset); setAdminUsersHasMore(users.length === 100)
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal memuat daftar pengguna') }
    finally { setAdminUsersLoading(false) }
  }, [request, adminUserRole, adminUserQuery, notify])

  useEffect(() => { void refresh().catch(e => notify(e instanceof Error ? e.message : 'Gagal memuat dashboard')) }, [refresh, notify])

  async function saveProgramPreferences(event: FormEvent) {
    event.preventDefault(); setBusy(true)
    try {
      const data = await request('/seller/program-preferences', { method: 'PUT', body: JSON.stringify(programPreferences) })
      setSellerApplication(data)
      notify('Preferensi program seller berhasil disimpan. Ini belum menjadi pemesanan iklan atau jaminan penayangan.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menyimpan preferensi program') }
    finally { setBusy(false) }
  }

  async function createStore(event: FormEvent) {
    event.preventDefault(); setBusy(true)
    try { await request('/seller/stores', { method: 'POST', body: JSON.stringify(storeForm) }); notify('Toko berhasil dibuat.'); await refresh() }
    catch (e) { notify(e instanceof Error ? e.message : 'Gagal membuat toko') }
    finally { setBusy(false) }
  }
  async function uploadProductImage(file: File) {
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
      notify('Pilih gambar JPG, PNG, atau WebP maksimal 5 MB.')
      return
    }
    setBusy(true)
    try {
      const data = new FormData()
      data.append('file', file)
      const result = await request('/seller/media/products', { method: 'POST', body: data }) as { image_url: string }
      setForm(current => ({ ...current, image_url: result.image_url }))
      notify('Foto produk berhasil diunggah.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Upload foto gagal') }
    finally { setBusy(false) }
  }

  async function createProduct(event: FormEvent) {
    event.preventDefault(); setBusy(true)
    try {
      const payload = { ...form, image_url: form.image_url.trim() || null, price_idr: Number(form.price_idr), stock_quantity: Number(form.stock_quantity) }
      if (editingProductId !== null) {
        await request('/seller/products/' + editingProductId, { method: 'PATCH', body: JSON.stringify(payload) })
        notify('Perubahan produk berhasil disimpan.')
      } else {
        await request('/seller/products', { method: 'POST', body: JSON.stringify(payload) })
        notify('Produk disimpan sebagai draft. Terbitkan setelah data siap.')
      }
      setEditingProductId(null)
      setForm({ name: '', slug: '', description: '', image_url: '', category_name: 'Fashion', price_idr: '', stock_quantity: '' })
      await refresh()
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal membuat produk') }
    finally { setBusy(false) }
  }
  async function publish(product: Product, status: 'active' | 'archived') {
    try { await request(`/seller/products/${product.id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }); await refresh(); notify('Status produk diperbarui.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Gagal mengubah produk') }
  }
  async function changeOrder(order: SellerOrder, status: string) {
    try { await request(`/seller/orders/${order.seller_order_id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }); await refresh(); notify('Status pesanan diperbarui.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Gagal memperbarui pesanan') }
  }
  async function saveShipment(order: SellerOrder) {
    const draft = shipmentDrafts[order.seller_order_id] || { courier_name: order.courier_name || '', tracking_number: order.tracking_number || '' }
    try {
      await request(`/seller/orders/${order.seller_order_id}/shipment`, { method: 'PATCH', body: JSON.stringify(draft) })
      await refresh(); notify('Data kurir dan nomor resi disimpan.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menyimpan data pengiriman') }
  }
  async function verifyLegalProfile(profile: LegalProfile) {
    try { await request(`/admin/seller-legal-profiles/${profile.id}/verify`, { method: 'POST', body: JSON.stringify({ note: 'NIB dan data legalitas telah diperiksa oleh admin.' }) }); await refresh(); notify('Status NIB ditandai terverifikasi. Pastikan pemeriksaan OSS dilakukan sebelum menyetujui seller.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Verifikasi NIB gagal') }
  }
  async function rejectLegalProfile(profile: LegalProfile) {
    try { await request(`/admin/seller-legal-profiles/${profile.id}/reject`, { method: 'POST', body: JSON.stringify({ note: 'Mohon periksa kembali NIB atau data legalitas usaha.' }) }); await refresh(); notify('Data legalitas ditolak dan perlu diperbaiki seller.') }
    catch (e) { notify(e instanceof Error ? e.message : 'Penolakan NIB gagal') }
  }
  async function moderate(application: Application, action: 'approve' | 'reject') {
    if (moderatingId !== null) return
    setModeratingId(application.id)
    try {
      await request(`/admin/seller-applications/${application.id}/${action}`, { method: 'POST' })
      await refresh()
      notify(`Pengajuan seller ${action === 'approve' ? 'disetujui' : 'ditolak'}.`)
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Moderasi gagal')
    } finally {
      setModeratingId(null)
    }
  }
  async function reviewPaymentSubmission(submission: PaymentSubmission, action: 'verify' | 'reject') {
    const note = action === 'verify'
      ? 'Transfer telah dicocokkan dengan mutasi rekening resmi.'
      : 'Transfer belum dapat dicocokkan; mohon seller/pembeli menghubungi dukungan.';
    try {
      await request(`/admin/payment-submissions/${submission.id}/review`, {
        method: 'POST',
        body: JSON.stringify({ action, note }),
      })
      await refresh()
      notify(action === 'verify'
        ? 'Pembayaran diverifikasi admin. Pastikan dana benar-benar masuk ke rekening.'
        : 'Konfirmasi transfer ditolak.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Pemeriksaan pembayaran gagal') }
  }

  async function respondToOrderCase(item: OrderCase) {
    const response = window.prompt('Tulis tanggapan seller (minimal 10 karakter):') || ''
    if (response.trim().length < 10) return
    try {
      await request(`/seller/order-cases/${item.id}/respond`, { method: 'POST', body: JSON.stringify({ response: response.trim() }) })
      await refresh()
      notify('Tanggapan seller berhasil dikirim ke admin.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal mengirim tanggapan') }
  }

  async function resolveOrderCase(item: OrderCase, action: 'resolved' | 'rejected' | 'need_more_info') {
    const note = window.prompt('Catatan penyelesaian kasus:') || ''
    if (note.trim().length < 3) return
    try {
      await request(`/admin/order-cases/${item.id}/resolve`, { method: 'POST', body: JSON.stringify({ action, note: note.trim() }) })
      await refresh()
      notify('Status kasus pesanan diperbarui.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal memperbarui kasus') }
  }

  async function submitCodRemittance(order: SellerOrder) {
    const courier_reference = (codReferences[order.seller_order_id] || '').trim()
    if (courier_reference.length < 4) { notify('Masukkan nomor bukti setoran kurir minimal 4 karakter.'); return }
    try {
      await request(`/seller/orders/${order.seller_order_id}/cod-remittance`, { method: 'POST', body: JSON.stringify({ courier_reference }) })
      await refresh()
      notify('Laporan setoran COD dikirim dan menunggu verifikasi admin.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal mengirim laporan COD') }
  }
  async function reviewRefundRequest(item: RefundRequest, action: 'approve' | 'reject') {
    const note = action === 'approve'
      ? 'Permohonan refund disetujui. Dana wajib dikembalikan melalui kanal pembayaran asal sebelum dikonfirmasi selesai.'
      : 'Permohonan refund ditolak setelah pemeriksaan admin.'
    try {
      await request(`/admin/refund-requests/${item.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ note }),
      })
      await refresh()
      notify(action === 'approve' ? 'Refund disetujui dan menunggu pengembalian dana aktual.' : 'Permohonan refund ditolak.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Pemeriksaan refund gagal') }
  }
  async function confirmRefundTransferred(item: RefundRequest) {
    const reference = window.prompt('Masukkan referensi transfer pengembalian dana yang sudah benar-benar dikirim:')
    if (!reference || reference.trim().length < 4) return
    try {
      await request(`/admin/refund-requests/${item.id}/confirm-refunded`, {
        method: 'POST',
        body: JSON.stringify({ refund_reference: reference.trim(), note: 'Pengembalian dana telah dilakukan dan dicocokkan oleh admin.' }),
      })
      await refresh()
      notify('Refund dicatat selesai. Pastikan referensi sesuai bukti transfer aktual.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Konfirmasi refund gagal') }
  }
  async function reviewCodRemittance(item: CodRemittance, action: 'verify' | 'reject') {
    try {
      await request(`/admin/cod-remittances/${item.id}/review`, { method: 'POST', body: JSON.stringify({ action, note: action === 'verify' ? 'Dana setoran COD telah dicocokkan dengan mutasi rekening.' : 'Setoran COD belum dapat dicocokkan dengan dana diterima.' }) })
      await refresh()
      notify(action === 'verify' ? 'Setoran COD diverifikasi.' : 'Laporan setoran COD ditolak.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal memeriksa setoran COD') }
  }

  async function submitPayoutBank(event: FormEvent) {
    event.preventDefault()
    try {
      await request('/seller/payout-bank-account', { method: 'POST', body: JSON.stringify(bankForm) })
      setBankForm({ bank_code: 'BCA', bank_name: 'Bank Central Asia', account_holder_name: '', account_number: '' })
      await refresh()
      notify('Rekening pencairan disimpan terenkripsi dan menunggu pemeriksaan admin.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Gagal menyimpan rekening pencairan') }
  }
  async function reviewPayoutBank(account: PayoutBankAccount, action: 'verify' | 'reject') {
    try {
      await request(`/admin/payout-bank-accounts/${account.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ note: action === 'verify' ? 'Rekening telah diperiksa melalui prosedur verifikasi internal.' : 'Rekening perlu diperbaiki; seller diminta menghubungi dukungan MAI.' }),
      })
      await refresh()
      notify(action === 'verify' ? 'Rekening ditandai terverifikasi.' : 'Rekening ditolak.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Pemeriksaan rekening gagal') }
  }
  async function submitPayoutRequest(event: FormEvent) {
    event.preventDefault()
    const amount = Number(payoutAmount)
    if (!Number.isSafeInteger(amount) || amount < 25_000) { notify('Minimum pencairan adalah Rp25.000.'); return }
    try {
      await request('/seller/payout-requests', {
        method: 'POST',
        headers: { 'Idempotency-Key': `mai-payout-${crypto.randomUUID()}` },
        body: JSON.stringify({ amount_idr: amount }),
      })
      setPayoutAmount('')
      await refresh()
      notify('Permintaan pencairan tercatat. Saldo tersedia dicadangkan sambil menunggu pemeriksaan admin.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Permintaan pencairan gagal') }
  }
  async function reviewPayoutRequest(payout: PayoutRequest, action: 'approve' | 'reject') {
    try {
      await request(`/admin/payout-requests/${payout.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ note: action === 'approve' ? 'Disetujui untuk diteruskan ke mitra pembayaran setelah integrasi tersedia.' : 'Permintaan ditolak setelah pemeriksaan admin.' }),
      })
      await refresh()
      notify(action === 'approve' ? 'Permintaan disetujui dan menunggu mitra pembayaran; belum ditransfer.' : 'Permintaan ditolak dan saldo dikembalikan ke seller.')
    } catch (e) { notify(e instanceof Error ? e.message : 'Pemeriksaan payout gagal') }
  }

  if (role !== 'seller' && role !== 'admin') return null
  const moduleItems = role === 'admin'
    ? [['overview', 'Ringkasan'], ['users', 'Pengguna'], ['orders', 'Pesanan'], ['payments', 'Pembayaran'], ['cases', 'Sengketa & refund'], ['sellers', 'Pengajuan & legalitas'], ['payouts', 'Pencairan'], ['promotions', 'Program & iklan']]
    : [['overview', 'Ringkasan'], ['products', 'Produk'], ['orders', 'Pesanan'], ['cases', 'Komplain'], ['wallet', 'Saldo & rekening'], ['promotions', 'Program & promosi']]
  const panel = (title: string, body: ReactNode) => <section id={role === 'admin' ? 'ramein-admin-users' : undefined} className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8"><h2 className="mb-4 text-2xl font-black text-mai-forest">{title}</h2><nav aria-label={role === 'admin' ? 'Modul Admin Center' : 'Modul Seller Center'} className="mb-6 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">{moduleItems.map(([key, label]) => <button key={key} type="button" aria-pressed={activeModule === key} onClick={() => setActiveModule(key)} className={'min-h-12 rounded-xl border px-3 py-2 text-sm font-bold transition ' + (activeModule === key ? 'border-orange-500 bg-orange-500 text-white shadow-sm' : 'border-orange-100 bg-white text-mai-forest hover:bg-orange-50')}>{label}</button>)}</nav>{body}</section>
  const visible = (module: string) => ({ display: activeModule === module ? undefined : 'none' } as const)

  if (role === 'admin') return panel('Admin marketplace · Legalitas & moderasi seller',
    <div className="space-y-6">
      <section id="admin-overview" className="rounded-3xl border border-orange-100 bg-gradient-to-br from-orange-50 to-amber-50 p-5" style={visible('overview')}>
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-black text-slate-900">Ringkasan marketplace</h3><p className="text-xs text-slate-500">Data operasional terbaru dari database MAI E-Commerce</p></div><button onClick={() => void refresh()} className="rounded-full bg-orange-500 px-4 py-2 text-xs font-bold text-white">Muat ulang</button></div>
        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            ['Total pengguna', adminSummary?.users_total ?? 0], ['Pembeli', adminSummary?.buyers_total ?? 0],
            ['Seller aktif', adminSummary?.sellers_total ?? 0], ['Pengajuan seller', adminSummary?.seller_applications_pending ?? 0],
            ['Toko aktif', adminSummary?.stores_active ?? 0], ['Total produk', adminSummary?.products_total ?? 0],
            ['Produk aktif', adminSummary?.products_active ?? 0], ['Total pesanan', adminSummary?.orders_total ?? 0],
            ['Pesanan pending', adminSummary?.orders_pending ?? 0], ['Pesanan batal', adminSummary?.orders_cancelled ?? 0],
          ].map(([label,value]) => <div key={String(label)} className="rounded-2xl border border-white bg-white/90 p-3"><p className="text-[11px] font-semibold text-slate-500">{label}</p><p className="mt-1 text-xl font-black text-slate-900">{adminSummary ? Number(value).toLocaleString('id-ID') : 'Belum tersedia'}</p></div>)}
        </div>
        <div className="mt-3 rounded-2xl bg-white p-4"><p className="text-xs text-slate-500">Nilai bruto pesanan tercatat (bukan pendapatan bersih / dana diterima)</p><p className="mt-1 text-2xl font-black text-orange-600">{adminSummary ? money(adminSummary.gross_order_value_idr) : 'Data ringkasan belum tersedia'}</p></div>
      </section>
      <section id="admin-users" className="rounded-2xl border border-blue-100 bg-white p-5" style={visible('users')}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h3 className="font-bold text-mai-forest">Manajemen pengguna · Buyer, Seller & Admin</h3><p className="text-xs text-slate-500">Daftar akun dari database. Password dan hash password tidak pernah ditampilkan.</p></div>
          <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800">{adminSummary ? adminSummary.users_total.toLocaleString('id-ID') : adminUsers.length} total akun</span>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-[1fr_180px_auto]">
          <input value={adminUserQuery} onChange={e => setAdminUserQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') void loadAdminUsers(0) }} placeholder="Cari nama, username, email, atau nomor HP" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>
          <select value={adminUserRole} onChange={e => setAdminUserRole(e.target.value)} className="rounded-xl border px-3 py-2.5 text-sm"><option value="all">Semua role</option><option value="buyer">Buyer</option><option value="seller">Seller</option><option value="admin">Admin</option></select>
          <button type="button" disabled={adminUsersLoading} onClick={() => void loadAdminUsers(0)} className="rounded-xl bg-mai-forest px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50">{adminUsersLoading ? 'Memuat…' : 'Cari pengguna'}</button>
        </div>
        <div className="mt-3 space-y-2">
          {adminUsers.length ? adminUsers.map(u => <article key={u.id} className="flex flex-col gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0"><p className="font-bold text-slate-900">{u.full_name} <span className="text-xs font-normal text-slate-500">(@{u.username})</span></p><p className="break-all text-xs text-slate-600">{u.email}{u.phone ? ' · '+u.phone : ''}</p><p className="mt-1 text-[11px] text-slate-500">Terdaftar {new Date(u.created_at).toLocaleString('id-ID')}{u.store_name ? ' · Toko: '+u.store_name : ''}{u.seller_application_status ? ' · Pengajuan: '+u.seller_application_status : ''}</p></div>
            <div className="flex shrink-0 items-center gap-2"><span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800">{u.role.toUpperCase()}</span><span className={u.status === 'active' ? 'rounded-full bg-green-50 px-2 py-1 text-xs text-green-700' : 'rounded-full bg-rose-50 px-2 py-1 text-xs text-rose-700'}>{u.status}</span></div>
          </article>) : <p className="py-5 text-center text-sm text-slate-500">{adminUsersLoading ? 'Memuat daftar pengguna…' : 'Belum ada pengguna pada halaman/filter ini.'}</p>}
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] text-slate-500">Menampilkan {adminUsers.length} akun · Halaman {Math.floor(adminUserOffset / 100) + 1} · Maksimal 100 akun per halaman.</p>
          <div className="flex gap-2"><button type="button" disabled={adminUsersLoading || adminUserOffset === 0} onClick={() => void loadAdminUsers(Math.max(0, adminUserOffset - 100))} className="rounded-full border px-4 py-2 text-xs font-bold disabled:opacity-40">Sebelumnya</button><button type="button" disabled={adminUsersLoading || !adminUsersHasMore} onClick={() => void loadAdminUsers(adminUserOffset + 100)} className="rounded-full border px-4 py-2 text-xs font-bold disabled:opacity-40">Berikutnya</button></div>
        </div>
      </section>
      <section id="admin-cases" className="rounded-2xl border bg-white p-5" style={visible('cases')}>
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-bold text-mai-forest">Retur & sengketa pembeli</h3><p className="text-xs text-slate-500">Kasus yang memerlukan pemeriksaan admin dan tanggapan seller.</p></div><button onClick={() => void refresh()} className="rounded-full border px-3 py-2 text-xs font-bold">Muat ulang</button></div>
        <div className="mt-3 space-y-3">{orderCases.length ? orderCases.map(item => <article key={item.id} className="rounded-xl border p-4"><div className="flex flex-wrap justify-between gap-2"><p className="font-bold">{item.order_number} · {item.case_type === 'return' ? 'Permintaan retur' : 'Sengketa'}</p><span className="text-xs font-bold uppercase text-amber-700">{item.status}</span></div><p className="mt-2 text-sm">{item.reason}</p>{item.evidence_url && <a className="mt-1 block break-all text-xs text-blue-700 underline" href={item.evidence_url} target="_blank" rel="noreferrer">Buka bukti pendukung</a>}{item.seller_response && <p className="mt-2 rounded-lg bg-slate-50 p-3 text-xs">Tanggapan seller: {item.seller_response}</p>}<div className="mt-3 flex flex-wrap gap-2"><button onClick={() => void resolveOrderCase(item,'resolved')} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Selesaikan</button><button onClick={() => void resolveOrderCase(item,'need_more_info')} className="rounded-full border px-3 py-2 text-xs">Minta informasi</button><button onClick={() => void resolveOrderCase(item,'rejected')} className="rounded-full border border-rose-200 px-3 py-2 text-xs text-rose-700">Tolak kasus</button></div></article>) : <p className="py-4 text-sm text-slate-500">Tidak ada kasus retur atau sengketa yang terbuka.</p>}</div>
      </section>
      <section id="admin-refunds" className="rounded-2xl border border-rose-200 bg-white p-5" style={visible('cases')}>
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-bold text-mai-forest">Manajemen pengembalian dana</h3><p className="text-xs text-slate-500">Setujui atau tolak permohonan. Konfirmasi selesai hanya dilakukan setelah dana benar-benar dikirim dan referensinya cocok.</p></div><button onClick={() => void refresh()} className="rounded-full border px-3 py-2 text-xs font-bold">Muat ulang</button></div>
        <div className="mt-3 space-y-3">{refundRequests.length ? refundRequests.map(item => <article key={item.id} className="rounded-xl border p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><p className="font-bold">{item.order_number} · {money(item.amount_idr)}</p><p className="mt-1 text-xs text-slate-500">Permohonan #{item.id} · {new Date(item.created_at).toLocaleString('id-ID')}</p></div><span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">{item.status === 'pending_review' ? 'Menunggu pemeriksaan' : 'Menunggu pengembalian dana'}</span></div><p className="mt-3 text-sm">{item.reason}</p>{item.admin_note && <p className="mt-2 text-xs text-slate-500">Catatan: {item.admin_note}</p>}<div className="mt-3 flex flex-wrap gap-2">{item.status === 'pending_review' ? <><button onClick={() => void reviewRefundRequest(item,'approve')} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Setujui refund</button><button onClick={() => void reviewRefundRequest(item,'reject')} className="rounded-full border border-rose-200 px-4 py-2 text-xs font-bold text-rose-700">Tolak</button></> : <button onClick={() => void confirmRefundTransferred(item)} className="rounded-full bg-rose-700 px-4 py-2 text-xs font-bold text-white">Konfirmasi dana sudah dikirim</button>}</div></article>) : <p className="py-4 text-sm text-slate-500">Tidak ada permohonan refund yang menunggu tindakan.</p>}</div>
      </section>
      <section id="admin-orders" className="rounded-2xl border bg-white p-5" style={visible('orders')}>
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-bold text-mai-forest">Manajemen pesanan</h3><p className="text-xs text-slate-500">Pantau pembayaran dan pemenuhan per toko. Pembayaran belum diverifikasi gateway.</p></div><select value={adminOrderFilter} onChange={e => setAdminOrderFilter(e.target.value)} className="rounded-xl border px-3 py-2 text-sm"><option value="all">Semua status</option><option value="pending">Pending</option><option value="processing">Diproses</option><option value="shipped">Dikirim</option><option value="completed">Selesai</option><option value="cancelled">Dibatalkan</option></select></div>
        <div className="mt-3 space-y-3">{adminOrders.filter(o => adminOrderFilter === 'all' || o.status === adminOrderFilter).length ? adminOrders.filter(o => adminOrderFilter === 'all' || o.status === adminOrderFilter).map(o => <article key={o.order_number} className="rounded-2xl border border-slate-100 bg-slate-50 p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><p className="font-bold text-slate-900">{o.order_number}</p><p className="text-xs text-slate-500">Pembeli #{o.user_id} · {new Date(o.created_at).toLocaleString('id-ID')}</p></div><span className="rounded-full bg-white px-3 py-1 text-xs font-bold uppercase text-slate-700">{o.status}</span></div><div className="mt-3 flex flex-wrap gap-2 text-xs"><span className="rounded-full bg-amber-100 px-2 py-1 font-semibold text-amber-800">Pembayaran: {o.payment_status}</span><span className="rounded-full bg-white px-2 py-1 text-slate-600">Metode: {o.payment_method}</span></div><div className="mt-3 flex flex-wrap items-center justify-between gap-2"><div className="text-xs text-slate-500">{o.seller_orders.map((so,i) => <span key={so.store_id}>Toko #{so.store_id}: {so.status}{i < o.seller_orders.length-1 ? ' · ' : ''}</span>)}</div><strong className="text-sm text-slate-900">{money(o.total_amount_idr)}</strong></div></article>) : <p className="py-5 text-center text-sm text-slate-500">Tidak ada pesanan untuk filter ini.</p>}</div>
      </section>
      <section id="admin-payment-core" className="rounded-2xl border border-emerald-200 bg-white p-5 lg:col-span-2" style={visible('payments')}>
        <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-bold text-mai-forest">Payment Core · Midtrans & Settlement</h3><p className="mt-1 text-xs text-slate-500">Monitoring pembayaran, saldo tertahan, kewajiban seller, dan antrean pencairan. Angka merupakan ledger internal RAMEIN.</p></div><span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">Model HOLD</span></div>
        {paymentOperations ? <>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Penjualan tercatat</p><p className="mt-1 font-black">{money(paymentOperations.ledger.gross_sales_idr)}</p></div>
            <div className="rounded-xl bg-amber-50 p-3"><p className="text-xs text-amber-800">Saldo seller tertahan</p><p className="mt-1 font-black text-amber-900">{money(paymentOperations.seller_wallets.pending_balance_idr)}</p><p className="text-[11px] text-amber-800">{paymentOperations.ledger.held.entry_count} transaksi belum dilepas</p></div>
            <div className="rounded-xl bg-emerald-50 p-3"><p className="text-xs text-emerald-800">Saldo seller tersedia</p><p className="mt-1 font-black text-emerald-900">{money(paymentOperations.seller_wallets.available_balance_idr)}</p></div>
            <div className="rounded-xl bg-sky-50 p-3"><p className="text-xs text-sky-800">Dana pencairan dicadangkan</p><p className="mt-1 font-black text-sky-900">{money(paymentOperations.seller_wallets.reserved_balance_idr)}</p></div>
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            <div className="rounded-xl border p-3"><p className="text-xs text-slate-500">Pendapatan fee marketplace</p><p className="font-bold">{money(paymentOperations.ledger.marketplace_fee_idr)}</p></div>
            <div className="rounded-xl border p-3"><p className="text-xs text-slate-500">Hak bersih seller tercatat</p><p className="font-bold">{money(paymentOperations.ledger.seller_net_idr)}</p></div>
            <div className="rounded-xl border p-3"><p className="text-xs text-slate-500">Kewajiban recovery/refund</p><p className="font-bold">{money(paymentOperations.seller_wallets.recovery_due_balance_idr)}</p></div>
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border p-3"><h4 className="text-sm font-bold">Antrean verifikasi pembayaran</h4><p className="mt-2 text-sm">Transfer bank: <b>{paymentOperations.manual_review.bank_transfer.pending_count}</b> · {money(paymentOperations.manual_review.bank_transfer.pending_amount_idr)}</p><p className="text-sm">Setoran COD: <b>{paymentOperations.manual_review.cod_remittance.pending_count}</b> · {money(paymentOperations.manual_review.cod_remittance.pending_amount_idr)}</p></div>
            <div className="rounded-xl border p-3"><h4 className="text-sm font-bold">Antrean payout seller</h4>{Object.entries(paymentOperations.payout_queue).length ? Object.entries(paymentOperations.payout_queue).map(([status, row]) => <p key={status} className="mt-1 text-sm">{status.replaceAll('_',' ')}: <b>{row.count}</b> · {money(row.amount_idr)}</p>) : <p className="mt-2 text-sm text-slate-500">Belum ada permintaan payout.</p>}</div>
          </div>
          <p className="mt-3 rounded-xl bg-amber-50 p-3 text-xs leading-5 text-amber-900">Midtrans adalah payment gateway. Saldo HOLD ini masih merupakan pencatatan kewajiban internal, bukan escrow eksternal terpisah. Pencairan otomatis belum aktif dan tetap menunggu dukungan mitra pembayaran yang disetujui.</p>
        </> : <p className="mt-3 text-sm text-slate-500">Ringkasan Payment Operations belum tersedia. Panel lain tetap dapat digunakan.</p>}
      </section>
      <section id="admin-ledger" className="rounded-2xl border border-emerald-200 bg-white p-5" style={visible('payments')}><h3 className="mb-1 font-bold text-mai-forest">Buku besar marketplace</h3><p className="mb-3 text-xs text-slate-500">Ringkasan nilai transaksi terverifikasi yang dicatat sistem. Angka ini merupakan catatan pembukuan internal, bukan bukti saldo rekening bank.</p><div className="grid gap-3 sm:grid-cols-3"><div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Nilai penjualan bruto</p><p className="font-black">{accounting ? money(accounting.totals.gross_amount_idr) : 'Belum tersedia'}</p></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Komisi marketplace</p><p className="font-black">{accounting ? money(accounting.totals.marketplace_fee_idr) : 'Belum tersedia'}</p></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Hak bersih seller</p><p className="font-black">{accounting ? money(accounting.totals.seller_net_idr) : 'Belum tersedia'}</p></div></div><div className="mt-3 space-y-2">{accounting?.entries.slice(0,8).map(entry => <div key={entry.id} className="flex flex-wrap justify-between gap-2 border-b py-2 text-xs"><span>Pesanan #{entry.order_id} · Seller #{entry.seller_user_id} · {entry.payment_method.toUpperCase()}</span><span className="font-semibold">{money(entry.gross_amount_idr)} · Fee {money(entry.marketplace_fee_idr)} · {entry.settlement_status === 'held' ? 'Ditahan' : 'Dirilis'}</span></div>)}</div></section>
      <section id="admin-bank-transfer" className="rounded-2xl border border-sky-200 bg-white p-5" style={visible('payments')}>
        <h3 className="mb-1 font-bold text-mai-forest">Verifikasi pembayaran transfer bank</h3>
        <p className="mb-3 text-xs text-slate-500">Periksa bukti dan cocokkan nominal, nama pengirim, serta referensi dengan mutasi rekening resmi. Tombol verifikasi hanya mencatat keputusan admin; jangan menyetujui sebelum dana benar-benar diterima.</p>
        {paymentSubmissions.length ? paymentSubmissions.map(item => <article key={item.id} className="flex flex-col gap-3 border-b py-3 last:border-0 sm:flex-row sm:items-center sm:justify-between">
          <div><p className="font-bold">{item.order_number} · {money(item.amount_idr)}</p><p className="text-xs text-slate-500">Pembeli #{item.buyer_user_id} · {item.payer_name} · Ref: {item.transfer_reference}</p><p className="text-xs text-slate-400">{new Date(item.created_at).toLocaleString('id-ID')}</p></div>
          <div className="flex gap-2"><button onClick={() => void reviewPaymentSubmission(item,'verify')} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Verifikasi dana masuk</button><button onClick={() => void reviewPaymentSubmission(item,'reject')} className="rounded-full border px-4 py-2 text-xs font-bold">Tolak</button></div>
        </article>) : <p className="text-sm text-slate-500">Tidak ada konfirmasi transfer yang menunggu pemeriksaan.</p>}
      </section>
      <section id="admin-cod" className="rounded-2xl border border-amber-200 bg-white p-5" style={visible('payments')}><h3 className="mb-1 font-bold text-mai-forest">Rekonsiliasi setoran COD</h3><p className="mb-3 text-xs text-slate-500">Cocokkan referensi setoran dengan mutasi rekening/dana yang benar-benar diterima sebelum verifikasi. Verifikasi ini tidak melakukan transfer otomatis ke seller.</p>{codRemittances.length ? codRemittances.map(item => <article key={item.id} className="flex flex-col gap-3 border-b py-3 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">{item.order_number} · {money(item.amount_idr)}</p><p className="text-xs text-slate-500">Toko #{item.store_id} · Kurir {item.courier_name} · Referensi {item.courier_reference}</p></div><div className="flex gap-2"><button onClick={() => void reviewCodRemittance(item,'verify')} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Verifikasi dana masuk</button><button onClick={() => void reviewCodRemittance(item,'reject')} className="rounded-full border px-4 py-2 text-xs font-bold">Tolak</button></div></article>) : <p className="text-sm text-slate-500">Tidak ada setoran COD menunggu verifikasi.</p>}</section>
      <section id="admin-nib" className="rounded-2xl border bg-white p-5" style={visible('sellers')}><h3 className="mb-3 font-bold text-mai-forest">Pemeriksaan NIB</h3><p className="mb-4 text-xs text-slate-500">Periksa nomor dan data usaha melalui OSS atau sumber resmi sebelum menandai terverifikasi. Tombol ini mencatat hasil pemeriksaan manual admin, bukan verifikasi otomatis pemerintah.</p>{legalProfiles.length ? legalProfiles.map(p => <article key={p.id} className="flex flex-col gap-3 border-b py-4 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">NIB {p.nib_number}</p><p className="text-sm text-slate-500">{p.business_entity_type.toUpperCase()} · KBLI {p.kbli_code}</p><p className="text-sm text-slate-500">{p.business_address}</p></div><div className="flex gap-2"><button onClick={() => void verifyLegalProfile(p)} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Tandai terverifikasi</button><button onClick={() => void rejectLegalProfile(p)} className="rounded-full border px-4 py-2 text-xs font-bold">Perlu perbaikan</button></div></article>) : <p className="text-sm text-slate-500">Tidak ada NIB yang menunggu pemeriksaan.</p>}</section>
      <section id="admin-payouts" className="rounded-2xl border bg-white p-5" style={visible('payouts')}><h3 className="mb-3 font-bold text-mai-forest">Permintaan pencairan seller</h3><p className="mb-3 text-xs text-slate-500">Persetujuan admin hanya menandai permintaan siap diteruskan ke mitra pembayaran. Tidak ada transfer otomatis yang dilakukan saat ini.</p>{pendingPayoutRequests.length ? pendingPayoutRequests.map(p => <article key={p.id} className="flex flex-col gap-3 border-b py-4 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">{money(p.amount_idr)} · {p.bank_name}</p><p className="text-sm text-slate-500">{p.masked_account_number} · Permintaan #{p.id}</p></div><div className="flex gap-2"><button onClick={() => void reviewPayoutRequest(p,'approve')} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Setujui</button><button onClick={() => void reviewPayoutRequest(p,'reject')} className="rounded-full border px-4 py-2 text-xs font-bold">Tolak & kembalikan saldo</button></div></article>) : <p className="text-sm text-slate-500">Belum ada permintaan pencairan.</p>}</section>
      <section id="admin-bank-accounts" className="rounded-2xl border bg-white p-5" style={visible('payouts')}><h3 className="mb-3 font-bold text-mai-forest">Verifikasi rekening pencairan seller</h3><p className="mb-3 text-xs text-slate-500">Periksa kesesuaian nama pemilik dan rekening melalui prosedur resmi. Nomor rekening ditampilkan tersamarkan; aplikasi tidak melakukan verifikasi otomatis ke bank.</p>{pendingBankAccounts.length ? pendingBankAccounts.map(a => <article key={a.id} className="flex flex-col gap-3 border-b py-4 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">{a.bank_name} ({a.bank_code}) · {a.masked_account_number}</p><p className="text-sm text-slate-500">{a.account_holder_name}</p></div><div className="flex gap-2"><button onClick={() => void reviewPayoutBank(a,'verify')} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Tandai valid</button><button onClick={() => void reviewPayoutBank(a,'reject')} className="rounded-full border px-4 py-2 text-xs font-bold">Tolak</button></div></article>) : <p className="text-sm text-slate-500">Tidak ada rekening yang menunggu pemeriksaan.</p>}</section>
      <section id="admin-seller-programs" className="rounded-2xl border border-violet-200 bg-white p-5 lg:col-span-2" style={visible('promotions')}><h3 className="mb-1 font-bold text-mai-forest">Minat Program & Iklan Seller Aktif</h3><p className="mb-3 text-xs text-slate-500">Daftar seller yang berminat mengikuti RAMEIN Mall, iklan homepage, promosi game atau agenda kampanye. Belum merupakan booking berbayar.</p>{sellerProgramInterests.length ? sellerProgramInterests.map(a => <article key={a.id} className="border-b py-3 last:border-0"><p className="font-bold">{a.store_name || a.business_name}</p><p className="text-xs text-slate-500">{a.business_name} · {a.contact_phone} · Produk: {a.product_categories || '-'}</p><div className="mt-2 flex flex-wrap gap-1.5">{a.mall_opt_in && <span className="rounded-full bg-violet-50 px-2 py-1 text-[10px] font-bold text-violet-700">RAMEIN Mall</span>}{a.homepage_ads_opt_in && <span className="rounded-full bg-orange-50 px-2 py-1 text-[10px] font-bold text-orange-700">Homepage Ads</span>}{a.game_promotion_opt_in && <span className="rounded-full bg-lime-50 px-2 py-1 text-[10px] font-bold text-lime-800">Game Promotion</span>}</div>{a.event_interests && <p className="mt-1 text-xs text-slate-500">Agenda: {a.event_interests}</p>}</article>) : <p className="text-sm text-slate-500">Belum ada seller aktif yang mendaftarkan minat program.</p>}</section>
      <section id="admin-seller-applications" className="rounded-2xl border bg-white p-5" style={visible('sellers')}><h3 className="mb-3 font-bold text-mai-forest">Pengajuan akun seller</h3>{applications.length ? applications.map(a => <article key={a.id} className="flex flex-col gap-3 border-b py-4 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">{a.business_name}</p><p className="text-sm text-slate-500">{a.contact_phone}</p><p className="text-sm text-slate-500">{a.description}</p><p className="mt-1 text-xs text-slate-600">Toko: {a.store_name || a.business_name} · Produk: {a.product_categories || 'Belum ditentukan'}</p><p className={`mt-1 text-xs font-semibold ${a.legal_status === 'verified' ? 'text-emerald-700' : 'text-amber-700'}`}>Status NIB: {a.legal_status === 'verified' ? 'Terverifikasi' : a.legal_status === 'pending_review' ? 'Menunggu pemeriksaan admin' : a.legal_status === 'rejected' ? 'Ditolak · perlu perbaikan' : 'Belum diserahkan'}{a.nib_number ? ` · NIB ${a.nib_number}` : ''}</p>{a.legal_status !== 'verified' && <p className="mt-1 text-xs text-amber-700">Persetujuan seller dikunci sampai pemohon mengirim NIB dan admin memverifikasinya pada bagian Pemeriksaan NIB.</p>}<div className="mt-2 flex flex-wrap gap-1.5">{a.mall_opt_in && <span className="rounded-full bg-violet-50 px-2 py-1 text-[10px] font-bold text-violet-700">Minat RAMEIN Mall</span>}{a.homepage_ads_opt_in && <span className="rounded-full bg-orange-50 px-2 py-1 text-[10px] font-bold text-orange-700">Minat iklan homepage</span>}{a.game_promotion_opt_in && <span className="rounded-full bg-lime-50 px-2 py-1 text-[10px] font-bold text-lime-800">Minat promosi game</span>}</div>{a.event_interests && <p className="mt-1 text-xs text-slate-500">Agenda: {a.event_interests}</p>}</div><div className="relative z-10 grid w-full grid-cols-2 gap-2 sm:w-auto sm:min-w-48"><button type="button" disabled={moderatingId !== null || a.legal_status !== 'verified'} aria-label={`Setujui pengajuan seller ${a.store_name || a.business_name}`} onClick={() => void moderate(a, 'approve')} className="min-h-12 touch-manipulation cursor-pointer rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white shadow-sm disabled:cursor-not-allowed disabled:opacity-40">{moderatingId === a.id ? 'Memproses…' : a.legal_status === 'verified' ? 'Setujui' : 'NIB belum valid'}</button><button type="button" disabled={moderatingId !== null} aria-label={`Tolak pengajuan seller ${a.store_name || a.business_name}`} onClick={() => void moderate(a, 'reject')} className="min-h-12 touch-manipulation cursor-pointer rounded-full border border-slate-300 bg-white px-5 py-3 text-sm font-bold text-slate-800 shadow-sm disabled:cursor-wait disabled:opacity-60">Tolak</button></div></article>) : <p className="text-sm text-slate-500">Tidak ada pengajuan seller yang menunggu.</p>}</section>
    </div>
  )

  if (!store) return panel('Seller Center · Buat toko pertama', <div className="max-w-xl rounded-2xl border bg-white p-5"><p className="mb-4 text-sm text-slate-600">Akun seller telah disetujui. Lengkapi identitas toko sebelum menambahkan produk.</p><form onSubmit={e => void createStore(e)} className="space-y-3"><input required minLength={2} value={storeForm.name} onChange={e => setStoreForm({...storeForm,name:e.target.value})} placeholder="Nama toko" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input required pattern="[a-z0-9]+(-[a-z0-9]+)*" value={storeForm.slug} onChange={e => setStoreForm({...storeForm,slug:e.target.value})} placeholder="slug-toko" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><textarea value={storeForm.description} onChange={e => setStoreForm({...storeForm,description:e.target.value})} placeholder="Deskripsi toko" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><button disabled={busy} className="rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white">Buat toko</button></form></div>)

  return panel('Seller Center · Kelola toko',
    <div className="grid gap-6 lg:grid-cols-2">
      <section id="seller-programs" className="rounded-2xl border border-violet-200 bg-white p-5 lg:col-span-2" style={visible('promotions')}><div className="mb-3"><h3 className="font-bold text-mai-forest">Program & Promosi RAMEIN</h3><p className="mt-1 text-xs text-slate-500">Atur minat program toko. Tim RAMEIN akan menghubungi seller untuk kurasi, harga, jadwal dan persetujuan terpisah.</p></div><form onSubmit={e => void saveProgramPreferences(e)} className="grid gap-4 md:grid-cols-2"><div className="space-y-3"><label className="flex items-start gap-3 rounded-xl border p-3"><input type="checkbox" checked={programPreferences.mall_opt_in} onChange={e => setProgramPreferences({...programPreferences,mall_opt_in:e.target.checked})} className="mt-1"/><span><b className="block text-sm">RAMEIN Mall</b><span className="text-xs text-slate-500">Minat mengikuti program toko pilihan/kurasi</span></span></label><label className="flex items-start gap-3 rounded-xl border p-3"><input type="checkbox" checked={programPreferences.homepage_ads_opt_in} onChange={e => setProgramPreferences({...programPreferences,homepage_ads_opt_in:e.target.checked})} className="mt-1"/><span><b className="block text-sm">Iklan halaman depan</b><span className="text-xs text-slate-500">Minat produk ditampilkan pada area promosi homepage</span></span></label><label className="flex items-start gap-3 rounded-xl border p-3"><input type="checkbox" checked={programPreferences.game_promotion_opt_in} onChange={e => setProgramPreferences({...programPreferences,game_promotion_opt_in:e.target.checked})} className="mt-1"/><span><b className="block text-sm">Promosi game & misi</b><span className="text-xs text-slate-500">Minat produk masuk hadiah, misi atau campaign game</span></span></label></div><div className="rounded-xl bg-slate-50 p-3"><p className="mb-2 text-sm font-bold">Agenda kegiatan</p>{[['bazaar','Bazar / pameran'],['flash_sale','Flash sale / kampanye promo'],['live_shopping','Live shopping'],['seasonal_campaign','Kampanye hari besar / musiman']].map(([value,label]) => <label key={value} className="mb-2 flex gap-2 text-sm"><input type="checkbox" checked={programPreferences.event_interests.includes(value)} onChange={e => setProgramPreferences({...programPreferences,event_interests:e.target.checked ? [...programPreferences.event_interests,value] : programPreferences.event_interests.filter(item => item !== value)})}/>{label}</label>)}</div><div className="md:col-span-2 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between"><p className="text-[11px] leading-4 text-slate-500">Status pengajuan toko: {sellerApplication?.status || 'Tidak tersedia'}. Preferensi hanya menyatakan minat; belum ada biaya yang ditagihkan dan penempatan iklan belum aktif.</p><button disabled={busy} className="rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white disabled:opacity-50">Simpan preferensi</button></div></form></section>
      <div id="seller-wallet" className="rounded-2xl border bg-white p-5 lg:col-span-2" style={visible('wallet')}><h3 className="mb-3 font-bold text-mai-forest">MAI Seller Wallet</h3><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><div className="rounded-xl bg-emerald-50 p-4"><p className="text-xs text-slate-500">Saldo tersedia</p><p className="mt-1 text-xl font-black text-mai-forest">{money(wallet?.available_balance_idr || 0)}</p></div><div className="rounded-xl bg-amber-50 p-4"><p className="text-xs text-slate-500">Saldo tertunda</p><p className="mt-1 text-xl font-black text-mai-forest">{money(wallet?.pending_balance_idr || 0)}</p></div><div className="rounded-xl bg-slate-100 p-4"><p className="text-xs text-slate-500">Saldo dicadangkan</p><p className="mt-1 text-xl font-black text-mai-forest">{money(wallet?.reserved_balance_idr || 0)}</p></div><div className="rounded-xl bg-rose-50 p-4"><p className="text-xs text-slate-500">Kewajiban pemulihan</p><p className="mt-1 text-xl font-black text-rose-800">{money(wallet?.recovery_due_balance_idr || 0)}</p></div></div><p className="mt-3 text-xs text-slate-500">Saldo saat ini hanya berasal dari transaksi yang telah dikreditkan melalui sistem pembayaran. Karena payment gateway belum terhubung, saldo baru akan tetap Rp0.</p>{payoutBankAccount?.verification_status === 'verified' ? <form onSubmit={e => void submitPayoutRequest(e)} className="mt-4 flex flex-col gap-2 sm:flex-row"><input required type="number" min={wallet?.withdrawal_minimum_idr || 25000} max={wallet?.available_balance_idr || 0} step="1" value={payoutAmount} onChange={e => setPayoutAmount(e.target.value)} placeholder="Nominal pencairan (IDR)" className="w-full rounded-xl border px-3 py-2.5 text-sm sm:max-w-xs"/><button disabled={!wallet?.payout_available} className="rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white disabled:opacity-40">Ajukan pencairan</button></form> : <p className="mt-4 text-xs text-amber-700">Rekening bank yang terverifikasi diperlukan sebelum mengajukan pencairan.</p>}<div className="mt-5 grid gap-5 lg:grid-cols-2"><div><h4 className="mb-2 text-sm font-bold">Riwayat saldo</h4>{walletLedger.length ? walletLedger.map(entry => <div key={entry.id} className="flex justify-between gap-3 border-b py-2 text-xs"><div><p className="font-semibold">{entry.description || entry.entry_type}</p><p className="text-slate-500">{entry.balance_bucket} · {new Date(entry.created_at).toLocaleString('id-ID')}</p></div><p className={entry.amount_idr < 0 ? 'font-bold text-rose-600' : 'font-bold text-emerald-700'}>{entry.amount_idr < 0 ? '-' : '+'}{money(Math.abs(entry.amount_idr))}</p></div>) : <p className="text-xs text-slate-500">Belum ada transaksi saldo.</p>}</div><div><h4 className="mb-2 text-sm font-bold">Riwayat pencairan</h4>{payoutRequests.length ? payoutRequests.map(p => <div key={p.id} className="border-b py-2 text-xs"><p className="font-bold">{money(p.amount_idr)} · {p.status}</p><p className="text-slate-500">{p.bank_name} · {p.masked_account_number} · {new Date(p.created_at).toLocaleString('id-ID')}</p></div>) : <p className="text-xs text-slate-500">Belum ada permintaan pencairan.</p>}</div></div></div>
      <div id="seller-bank-account" className="rounded-2xl border bg-white p-5 lg:col-span-2" style={visible('wallet')}><h3 className="mb-3 font-bold text-mai-forest">Rekening pencairan</h3>{payoutBankAccount ? <div><p className="font-semibold">{payoutBankAccount.bank_name} · {payoutBankAccount.masked_account_number}</p><p className="text-sm text-slate-600">Atas nama {payoutBankAccount.account_holder_name}</p><p className="mt-2 text-xs font-bold uppercase text-mai-green">Status: {payoutBankAccount.verification_status === 'pending_review' ? 'Menunggu verifikasi' : payoutBankAccount.verification_status === 'verified' ? 'Terverifikasi' : 'Ditolak'}</p><p className="mt-2 text-xs text-slate-500">Untuk keamanan, perubahan rekening yang sudah didaftarkan harus melalui dukungan MAI.</p></div> : <><p className="mb-3 text-sm text-slate-600">Tambahkan rekening atas nama pemilik usaha untuk pencairan saldo setelah fitur payout dan mitra pembayaran resmi diaktifkan. Nomor rekening disimpan terenkripsi.</p><form onSubmit={e => void submitPayoutBank(e)} className="grid gap-3 sm:grid-cols-2"><select value={bankForm.bank_code} onChange={e => setBankForm({...bankForm,bank_code:e.target.value,bank_name:e.target.selectedOptions[0]?.text || e.target.value})} className="w-full rounded-xl border px-3 py-2.5 text-sm"><option value="BCA">Bank Central Asia</option><option value="BRI">Bank Rakyat Indonesia</option><option value="BNI">Bank Negara Indonesia</option><option value="MANDIRI">Bank Mandiri</option><option value="BSI">Bank Syariah Indonesia</option><option value="CIMB">CIMB Niaga</option><option value="OTHER">Bank lainnya</option></select><input required minLength={2} maxLength={120} value={bankForm.account_holder_name} onChange={e => setBankForm({...bankForm,account_holder_name:e.target.value})} placeholder="Nama sesuai rekening" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input required inputMode="numeric" pattern="[0-9]{6,30}" minLength={6} maxLength={30} value={bankForm.account_number} onChange={e => setBankForm({...bankForm,account_number:e.target.value.replace(/\D/g,'').slice(0,30)})} placeholder="Nomor rekening" className="w-full rounded-xl border px-3 py-2.5 text-sm sm:col-span-2"/><button className="rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white sm:col-span-2">Simpan rekening</button></form></>}</div>
      <div id="seller-products" className="rounded-2xl border bg-white p-5" style={visible('products')}><div className="mb-4 flex items-center justify-between"><h3 className="font-bold text-mai-forest">{editingProductId !== null ? "Edit produk" : "Tambah produk"}</h3>{editingProductId !== null && <button type="button" onClick={() => { setEditingProductId(null); setForm({ name: "", slug: "", description: "", image_url: "", category_name: "Fashion", price_idr: "", stock_quantity: "" }) }} className="text-xs font-semibold text-rose-600">Batal edit</button>}</div><form onSubmit={e => void createProduct(e)} className="space-y-3"><input required minLength={2} value={form.name} onChange={e => setForm({...form,name:e.target.value})} placeholder="Nama produk" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input required pattern="[a-z0-9]+(-[a-z0-9]+)*" value={form.slug} onChange={e => setForm({...form,slug:e.target.value})} placeholder="slug-produk (huruf kecil, angka, tanda -)" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input value={form.category_name} onChange={e => setForm({...form,category_name:e.target.value})} placeholder="Kategori" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><textarea value={form.description} onChange={e => setForm({...form,description:e.target.value})} placeholder="Deskripsi produk" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><label className="block text-sm font-medium">Foto produk (JPG/PNG/WebP, maks. 5 MB)<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={e => { const file = e.target.files?.[0]; if (file) void uploadProductImage(file) }} className="mt-1 block w-full rounded-xl border px-3 py-2 text-sm"/></label><input type="url" value={form.image_url} onChange={e => setForm({...form,image_url:e.target.value})} placeholder="Atau URL foto HTTPS" className="w-full rounded-xl border px-3 py-2.5 text-sm"/>{form.image_url && <img src={form.image_url} alt="Pratinjau foto produk" className="h-24 w-24 rounded-xl object-cover"/>}<div className="grid grid-cols-2 gap-3"><input required type="number" min="1" value={form.price_idr} onChange={e => setForm({...form,price_idr:e.target.value})} placeholder="Harga (IDR)" className="w-full rounded-xl border px-3 py-2.5 text-sm"/><input required type="number" min="0" value={form.stock_quantity} onChange={e => setForm({...form,stock_quantity:e.target.value})} placeholder="Stok" className="w-full rounded-xl border px-3 py-2.5 text-sm"/></div><button disabled={busy} className="w-full rounded-full bg-mai-forest py-3 text-sm font-bold text-white">{editingProductId !== null ? "Simpan perubahan" : "Simpan produk"}</button></form></div>
      <div id="seller-product-list" className="rounded-2xl border bg-white p-5" style={visible('products')}><h3 className="mb-4 font-bold text-mai-forest">Produk saya</h3>{products.length ? products.map(p => <article key={p.id} className="flex items-center justify-between gap-3 border-b py-3 last:border-0"><div className="flex min-w-0 items-center gap-3">{p.image_url ? <img src={p.image_url} alt={p.name} loading="lazy" className="h-14 w-14 rounded-lg object-cover"/> : <div className="flex h-14 w-14 items-center justify-center rounded-lg bg-lime-50 text-xl text-mai-green">✦</div>}<div><p className="font-semibold">{p.name}</p><p className="text-xs text-slate-500">{money(p.price_idr)} · Stok {p.stock_quantity} · {p.status}</p></div></div><div className="flex flex-wrap gap-2"><button onClick={() => { setEditingProductId(p.id); setForm({ name: p.name, slug: p.slug, description: p.description || "", image_url: p.image_url || "", category_name: p.category_name, price_idr: String(p.price_idr), stock_quantity: String(p.stock_quantity) }) }} className="rounded-full border px-3 py-2 text-xs">Edit</button>{p.status === 'active' ? <button onClick={() => void publish(p,'archived')} className="rounded-full border px-3 py-2 text-xs">Arsipkan</button> : <button disabled={p.stock_quantity < 1} onClick={() => void publish(p,'active')} className="rounded-full bg-mai-green px-3 py-2 text-xs font-bold text-white disabled:opacity-40">Terbitkan</button>}</div></article>) : <p className="text-sm text-slate-500">Belum ada produk.</p>}</div>
      <div id="seller-cases" className="rounded-2xl border bg-white p-5 lg:col-span-2" style={visible('cases')}><h3 className="mb-3 font-bold text-mai-forest">Kasus retur & komplain</h3>{sellerCases.length ? sellerCases.map(item => <article key={item.id} className="border-b py-3 last:border-0"><div className="flex justify-between gap-2"><p className="text-sm font-bold">{item.order_number} · {item.case_type === 'return' ? 'Retur' : 'Sengketa'}</p><span className="text-xs font-bold">{item.status}</span></div><p className="mt-1 text-xs text-slate-600">{item.reason}</p>{item.evidence_url && <a href={item.evidence_url} target="_blank" rel="noreferrer" className="text-xs text-blue-700 underline">Bukti pembeli</a>}{item.status === 'open' || item.status === 'need_more_info' ? <button onClick={() => void respondToOrderCase(item)} className="mt-2 rounded-full border px-3 py-2 text-xs font-bold">Kirim tanggapan</button> : <p className="mt-2 text-xs text-slate-500">Tanggapan: {item.seller_response || 'Belum ada'}</p>}</article>) : <p className="text-sm text-slate-500">Belum ada kasus retur atau komplain.</p>}</div>
      <div id="seller-orders" className="rounded-2xl border bg-white p-5 lg:col-span-2" style={visible('orders')}><h3 className="mb-1 font-bold text-mai-forest">Pesanan toko</h3><p className="mb-3 text-xs text-slate-500">Seller memproses dan mengirim pesanan. Pembatalan seluruh pesanan yang belum dibayar dilakukan oleh pembeli; permintaan pembatalan atau refund lainnya ditangani melalui dukungan marketplace.</p>{sellerOrders.length ? sellerOrders.map(o => <article key={o.seller_order_id} className="flex flex-col gap-3 border-b py-4 last:border-0 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-bold">{o.order_number} · {money(o.total_amount_idr)}</p><p className="text-xs text-slate-500">{o.items.map(i => `${i.product_name} × ${i.quantity}`).join(', ')}</p><p className="mt-1 text-xs font-bold uppercase text-mai-green">{o.status}</p><p className="mt-1 text-xs font-semibold text-slate-600">Pembayaran: {o.payment_method.toUpperCase()} · {o.payment_status === 'paid' ? 'LUNAS' : o.payment_method === 'cod' ? 'BAYAR SAAT TERIMA' : 'MENUNGGU PEMBAYARAN'}</p>{o.courier_name && <p className="text-xs text-slate-500">Kurir: {o.courier_name} · Resi: {o.tracking_number}</p>}{(o.status === 'pending' || o.status === 'processing') && <div className="mt-2 grid max-w-md grid-cols-1 gap-2 sm:grid-cols-2"><input value={(shipmentDrafts[o.seller_order_id]?.courier_name ?? o.courier_name) || ''} onChange={e => setShipmentDrafts(v => ({...v,[o.seller_order_id]:{courier_name:e.target.value,tracking_number:v[o.seller_order_id]?.tracking_number ?? o.tracking_number ?? ''}}))} placeholder="Kurir (JNE, J&T, dll.)" className="rounded-lg border px-3 py-2 text-xs"/><input value={(shipmentDrafts[o.seller_order_id]?.tracking_number ?? o.tracking_number) || ''} onChange={e => setShipmentDrafts(v => ({...v,[o.seller_order_id]:{courier_name:v[o.seller_order_id]?.courier_name ?? o.courier_name ?? '',tracking_number:e.target.value}}))} placeholder="Nomor resi" className="rounded-lg border px-3 py-2 text-xs"/><button onClick={() => void saveShipment(o)} className="rounded-full border px-3 py-2 text-xs sm:col-span-2">Simpan kurir & resi</button></div>}</div><div className="flex flex-wrap gap-2">{o.status === 'pending' && <button onClick={() => void changeOrder(o,'processing')} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Proses</button>}{o.status === 'processing' && <button onClick={() => void changeOrder(o,'shipped')} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Tandai dikirim</button>}{o.status === 'shipped' && <span className="rounded-full bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800">Menunggu konfirmasi penerimaan pembeli</span>}{o.payment_method === 'cod' && o.status !== 'cancelled' && o.payment_status !== 'paid' && <div className="mt-3 w-full max-w-md rounded-xl border border-amber-200 bg-amber-50 p-3"><p className="text-xs font-bold text-amber-900">Setoran COD dari kurir</p>{sellerCodRemittances[o.seller_order_id] && sellerCodRemittances[o.seller_order_id]?.status !== 'rejected' ? <p className="mt-1 text-xs text-amber-800">Referensi: {sellerCodRemittances[o.seller_order_id]?.courier_reference} · Status: {sellerCodRemittances[o.seller_order_id]?.status === 'pending_review' ? 'Menunggu verifikasi admin' : sellerCodRemittances[o.seller_order_id]?.status}</p> : <><p className="mt-1 text-xs text-amber-800">Setelah kurir menyetorkan uang COD, masukkan nomor bukti setoran untuk direkonsiliasi admin.</p><input value={codReferences[o.seller_order_id] || ''} onChange={e => setCodReferences(v => ({...v,[o.seller_order_id]:e.target.value}))} placeholder="Nomor bukti / referensi setoran" className="mt-2 w-full rounded-lg border px-3 py-2 text-xs"/><button onClick={() => void submitCodRemittance(o)} className="mt-2 rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white">Laporkan setoran COD</button></>}</div>}</div></article>) : <p className="text-sm text-slate-500">Belum ada pesanan untuk toko ini.</p>}</div>
    </div>
  )
}
