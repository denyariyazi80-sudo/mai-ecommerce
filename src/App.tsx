import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import RoleDashboard from './components/RoleDashboard'
import BuyerAddressBook from './components/BuyerAddressBook'
import BuyerExperienceReview from './components/BuyerExperienceReview'
import SellerLogisticsCenter from './components/SellerLogisticsCenter'
import BuyerShipmentTracking from './components/BuyerShipmentTracking'
import AdminLogisticsReviewCenter from './components/AdminLogisticsReviewCenter'
import { CourierReputationPanel, StoreExperienceSummary } from './components/PublicExperienceReputation'
import AffiliateCenter from './components/AffiliateCenter'
import BuyerRewardsCenter from './components/BuyerRewardsCenter'
import BuyerRewardCashout from './components/BuyerRewardCashout'
import RameinGameCenter from './components/RameinGameCenter'
import AdminRewardsManager from './components/AdminRewardsManager'
import AdminRewardCashouts from './components/AdminRewardCashouts'
import AdminGameCampaignManager from './components/AdminGameCampaignManager'
import SupportCenter from './components/SupportCenter'
import AdCampaignCenter, { HomepageAdStrip } from './components/AdCampaignCenter'
import { ExternalAdsAdminCenter, PublicAdvertiserBooking, LiveExternalAds } from './components/ExternalAdsCenter'
import BankTransferConfirmation from './components/BankTransferConfirmation'
import BusinessHub from './components/BusinessHub'
import RameinAcademy from './components/RameinAcademy'
import { RameinBrand, RameinMark } from './RameinBrand'
import { ArrowRight, BookOpen, Gamepad2, Gift, Heart, Loader2, LogOut, Search, ShoppingBag, Sparkles, Store, TicketPercent, Truck, UserRound, Users, X } from 'lucide-react'

// All browser API calls stay on the RAMEIN origin. Cloudflare Worker forwards /api/* to FastAPI.
const API = '' // Same-origin requests are routed securely by the RAMEIN Cloudflare Worker.
type User = { id: number; email: string; username: string; full_name: string; role: string; status: string }
type Product = { id: number; store_id: number; name: string; slug: string; description: string; image_url?: string | null; category_name: string; price_idr: number; stock_quantity: number; status: string }
type Cart = { items: { product_id: number; product_name: string; unit_price_idr: number; quantity: number; line_total_idr: number }[]; total_quantity: number; total_amount_idr: number }
type OrderHistory = { from_status: string | null; to_status: string; note: string; created_at: string }
type Order = { order_number: string; status: string; payment_status: string; payment_method: string; total_amount_idr: number; subtotal_amount_idr?: number; discount_amount_idr?: number; shipping_address: string; shipments: { store_id: number; status: string; courier_name?: string | null; tracking_number?: string | null; shipped_at?: string | null }[]; items: { product_id: number; store_id: number; product_name: string; unit_price_idr: number; quantity: number }[] }
type AuthResponse = { access_token: string; user: User }
type BuyerRewards = { balance_points: number; earning_rule: string; entries: { id: number; points: number; description: string; created_at: string }[] }
type BuyerAddress = { id: number; recipient_name: string; phone: string; label: string; province: string; city: string; district: string; postal_code: string; address_line: string; notes: string; is_default: boolean }
const asArray = <T,>(value: unknown): T[] => {
  if (Array.isArray(value)) return value as T[]
  if (value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items)) return (value as { items: T[] }).items
  return []
}
const money = (value: number) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value)
const categoryArtwork = (categoryName: string) => {
  const name = categoryName.toLowerCase()
  if (categoryName === 'Semua') return '/assets/categories/semua.svg'
  if (/makan|minum|food|grocery|sembako/.test(name)) return '/assets/categories/makanan.svg'
  if (/fashion|pakaian|baju|sepatu|tas/.test(name)) return '/assets/categories/fashion.svg'
  if (/elektronik|gadget|komputer|hp/.test(name)) return '/assets/categories/elektronik.svg'
  if (/rumah|dapur|furniture|perabot/.test(name)) return '/assets/categories/rumah.svg'
  if (/cantik|beauty|skincare|kosmetik/.test(name)) return '/assets/categories/kecantikan.svg'
  if (/anak|bayi|mainan|toy/.test(name)) return '/assets/categories/anak.svg'
  if (/olahraga|sport|fitness/.test(name)) return '/assets/categories/olahraga.svg'
  if (/buku|edukasi|alat tulis/.test(name)) return '/assets/categories/buku.svg'
  if (/otomotif|kendaraan|motor|mobil/.test(name)) return '/assets/categories/otomotif.svg'
  if (/kesehatan|health|farmasi/.test(name)) return '/assets/categories/kesehatan.svg'
  return '/assets/categories/semua.svg'
}


function PwaInstallPrompt() {
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null)
  const [installed, setInstalled] = useState(() => window.matchMedia('(display-mode: standalone)').matches || Boolean((navigator as Navigator & { standalone?: boolean }).standalone))
  const [helpOpen, setHelpOpen] = useState(false)

  useEffect(() => {
    const onPrompt = (event: Event) => {
      event.preventDefault()
      setInstallPrompt(event as BeforeInstallPromptEvent)
    }
    const onInstalled = () => {
      setInstalled(true)
      setInstallPrompt(null)
      setHelpOpen(false)
    }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  if (installed) return null

  const install = async () => {
    if (!installPrompt) {
      setHelpOpen(value => !value)
      return
    }
    await installPrompt.prompt()
    await installPrompt.userChoice
    setInstallPrompt(null)
  }

  return (
    <div className="fixed bottom-24 left-4 z-40 flex max-w-[calc(100vw-2rem)] flex-col items-start gap-2">
      {helpOpen && <div className="max-w-xs rounded-2xl border border-orange-100 bg-white p-3 text-xs leading-5 text-slate-700 shadow-xl">
        <p className="font-bold text-mai-forest">Cara memasang RAMEIN</p>
        <p className="mt-1">Di Chrome Android, buka menu ⋮ lalu pilih <b>Tambahkan ke layar utama</b> atau <b>Instal aplikasi</b>.</p>
      </div>}
      <button type="button" onClick={() => void install()} className="flex items-center gap-2 rounded-full bg-mai-forest px-4 py-3 text-sm font-bold text-white shadow-xl ring-2 ring-white">
        <ShoppingBag size={17}/> Pasang RAMEIN
      </button>
    </div>
  )
}

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

function App() {
  const [products, setProducts] = useState<Product[]>([])
  const [catalogUnavailable, setCatalogUnavailable] = useState(false)
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null)
  const [affiliateCode, setAffiliateCode] = useState<string>(() => window.sessionStorage.getItem("ramein_affiliate_code") || "")
  const [cart, setCart] = useState<Cart>({ items: [], total_quantity: 0, total_amount_idr: 0 })
  const [orders, setOrders] = useState<Order[]>([])
  const [manualTransferFallbacks, setManualTransferFallbacks] = useState<string[]>([])
  const [orderHistory, setOrderHistory] = useState<Record<string, OrderHistory[]>>({})
  const [historyLoading, setHistoryLoading] = useState<string | null>(null)
  const [savedAddresses, setSavedAddresses] = useState<BuyerAddress[]>([])
  const [selectedAddressId, setSelectedAddressId] = useState('')
  const [wishlistIds, setWishlistIds] = useState<number[]>([])
  const [referralProfile, setReferralProfile] = useState<{ code: string; referral_count: number } | null>(null)
  const [buyerRewards, setBuyerRewards] = useState<BuyerRewards | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState(() => localStorage.getItem('mai_access_token') || '')
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('Semua')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [authOpen, setAuthOpen] = useState(false)
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [cartOpen, setCartOpen] = useState(false)
  const [sellerOpen, setSellerOpen] = useState(false)
  const [ordersOpen, setOrdersOpen] = useState(false)
  const [academyOpen, setAcademyOpen] = useState(false)
  const [accountCenterOpen, setAccountCenterOpen] = useState(false)
  const [activePage, setActivePage] = useState<'home' | 'catalog' | 'seller' | 'account'>('home')
  const [address, setAddress] = useState('')
  const [voucherRedemptionCode, setVoucherRedemptionCode] = useState('')
  const [paymentMethod, setPaymentMethod] = useState<'qris' | 'bank_transfer' | 'ewallet' | 'cod'>('bank_transfer')
  const [authForm, setAuthForm] = useState({ username: '', email: '', password: '', full_name: '', referral_code: '', phone: '', birth_date: '', gender: 'prefer_not_to_say', account_type: 'buyer' as 'buyer' | 'seller' })
  const [sellerForm, setSellerForm] = useState({ business_name: '', store_name: '', contact_phone: '', description: '', product_categories: 'Fashion', nib_number: '', business_entity_type: 'perorangan', kbli_code: '', business_address: '', mall_opt_in: false, homepage_ads_opt_in: false, game_promotion_opt_in: false, event_interests: [] as string[] })

  const request = useCallback(async (path: string, options: RequestInit = {}) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      ...options,
      headers: { ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers },
    })
    const body = response.status === 204 ? null : await response.json().catch(() => null)
    if (!response.ok) {
      const detail = body?.detail
      const message = Array.isArray(detail)
        ? detail.map((item: { msg?: string; loc?: (string | number)[] }) => {
            const field = item.loc?.filter(part => part !== 'body').join('.')
            return field ? `${field}: ${item.msg || 'data tidak valid'}` : (item.msg || 'Data tidak valid')
          }).join('; ')
        : (typeof detail === 'string' ? detail : `Permintaan gagal (${response.status}) pada /api/v1${path}`)
      throw new Error(message)
    }
    return body
  }, [token])

  const loadProducts = useCallback(async () => {
    try {
      const params = new URLSearchParams()
      if (query.trim()) params.set('q', query.trim())
      if (category !== 'Semua') params.set('category', category)
      const data = await request(`/products?${params.toString()}`, { headers: {} })
      setProducts(asArray<Product>(data))
      setCatalogUnavailable(false)
    } catch {
      setProducts([])
      setCatalogUnavailable(true)
      setNotice('')
    }
  }, [request, query, category])

  const loadPrivateData = useCallback(async () => {
    if (!token) {
      setUser(null)
      setCart({ items: [], total_quantity: 0, total_amount_idr: 0 })
      setOrders([])
      setWishlistIds([])
      setReferralProfile(null)
      setBuyerRewards(null)
      setSavedAddresses([])
      setSelectedAddressId('')
      return
    }

    // Validate the session independently. A temporary failure in an optional
    // feature (rewards, referrals, addresses, etc.) must not log the buyer out.
    try {
      const profile = await request('/auth/me') as User
      setUser(profile)
      localStorage.setItem('mai_user', JSON.stringify(profile))
    } catch (error) {
      // Only an explicit authentication rejection invalidates the session.
      // A transient API/database/network failure must not silently log users out.
      const message = error instanceof Error ? error.message : ''
      if (/Valid bearer token required|401|unauthorized|not authenticated/i.test(message)) {
        localStorage.removeItem('mai_access_token')
        localStorage.removeItem('mai_user')
        setToken('')
        setUser(null)
      } else {
        const cached = localStorage.getItem('mai_user')
        if (cached) {
          try { setUser(JSON.parse(cached) as User) } catch { setUser(null) }
        }
      }
      return
    }

    const [cartData, orderData, wishlistData, referralData, addressData, rewardData] = await Promise.all([
      request('/cart').catch(() => null),
      request('/orders').catch(() => null),
      request('/wishlist').catch(() => null),
      request('/referrals/me').catch(() => null),
      request('/addresses').catch(() => null),
      request('/rewards/me').catch(() => null),
    ])

    setCart(cartData && typeof cartData === 'object' && Array.isArray((cartData as Cart).items)
      ? cartData as Cart
      : { items: [], total_quantity: 0, total_amount_idr: 0 })
    setOrders(asArray<Order>(orderData))
    setWishlistIds(asArray<{ product_id: number }>(wishlistData).map(item => item.product_id))
    setReferralProfile(referralData as { code: string; referral_count: number } | null)
    setBuyerRewards(rewardData as BuyerRewards | null)
    const addresses = asArray<BuyerAddress>(addressData)
    setSavedAddresses(addresses)
    const defaultAddress = addresses.find(item => item.is_default)
    setSelectedAddressId(defaultAddress ? String(defaultAddress.id) : '')
  }, [request, token])

  useEffect(() => { void loadProducts() }, [loadProducts])
  useEffect(() => { void loadPrivateData() }, [loadPrivateData])
  useEffect(() => {
    const match = window.location.pathname.match(/^\/r\/([A-Za-z0-9]+)\/?$/)
    if (!match) return
    const code = match[1]
    let active = true
    void (async () => {
      try {
        const attribution = await request(`/r/${encodeURIComponent(code)}`, { headers: {} }) as { product_slug: string; affiliate_code: string }
        const product = await request(`/products/${encodeURIComponent(attribution.product_slug)}`, { headers: {} }) as Product
        if (!active) return
        setSelectedProduct(product)
        setAffiliateCode(attribution.affiliate_code)
        window.sessionStorage.setItem("ramein_affiliate_code", attribution.affiliate_code)
        window.history.replaceState({}, '', '/')
      } catch (error) {
        if (!active) return
        setNotice(error instanceof Error ? error.message : 'Tautan affiliate tidak tersedia.')
        window.history.replaceState({}, '', '/')
      }
    })()
    return () => { active = false }
  }, [request])

  // Keep the discovery menu useful even before the catalog finishes loading.
  // Product-provided categories are appended without duplicating the curated set.
  const categories = useMemo(() => {
    const featured = ['Semua', 'Makanan', 'Fashion', 'Elektronik', 'Rumah', 'Kecantikan', 'Anak', 'Olahraga', 'Buku', 'Otomotif', 'Kesehatan']
    const known = new Set(featured.map(item => item.toLocaleLowerCase('id-ID')))
    const additional = Array.from(new Set(products
      .map(product => product.category_name?.trim())
      .filter((item): item is string => Boolean(item))
      .filter(item => !known.has(item.toLocaleLowerCase('id-ID')))))
      .sort((a, b) => a.localeCompare(b, 'id-ID'))
    return [...featured, ...additional]
  }, [products])

  async function submitAuth(event: FormEvent) {
    event.preventDefault(); setBusy(true); setNotice('')
    try {
      const endpoint = authMode === 'login' ? '/auth/login' : '/auth/register'
      // HTML date inputs return an empty string; the API expects a date or null.
      const payload = authMode === 'login'
        ? { username: authForm.username.trim().toLowerCase(), password: authForm.password }
        : {
            username: authForm.username.trim().toLowerCase(),
            email: authForm.email.trim().toLowerCase(),
            password: authForm.password,
            full_name: authForm.full_name.trim(),
            phone: authForm.phone.trim(),
            birth_date: authForm.birth_date || null,
            gender: authForm.gender,
            account_type: authForm.account_type,
            ...(authForm.referral_code.trim() ? { referral_code: authForm.referral_code.trim().toUpperCase() } : {}),
            ...(authForm.account_type === 'seller' ? {
              business_name: sellerForm.business_name.trim(),
              store_name: (sellerForm.store_name || sellerForm.business_name).trim(),
              product_categories: sellerForm.product_categories.split(',').map(v => v.trim()).filter(Boolean),
              nib_number: sellerForm.nib_number.trim(),
              business_entity_type: sellerForm.business_entity_type,
              kbli_code: sellerForm.kbli_code.trim(),
              business_address: sellerForm.business_address.trim(),
              mall_opt_in: sellerForm.mall_opt_in,
              homepage_ads_opt_in: sellerForm.homepage_ads_opt_in,
              game_promotion_opt_in: sellerForm.game_promotion_opt_in,
              event_interests: sellerForm.event_interests,
            } : {}),
          }
      const data = await request(endpoint, { method: 'POST', body: JSON.stringify(payload) }) as AuthResponse
      // Verify the returned token against /auth/me before closing the login
      // dialog. This catches token/session problems at the point of login.
      const profileResponse = await fetch(`${API}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${data.access_token}` },
      })
      const profileBody = await profileResponse.json().catch(() => null)
      if (!profileResponse.ok) {
        const detail = profileBody?.detail
        throw new Error(typeof detail === 'string' ? `Sesi login belum valid: ${detail}` : `Login diterima tetapi verifikasi sesi gagal (HTTP ${profileResponse.status}).`)
      }
      const verifiedUser = profileBody as User
      localStorage.setItem('mai_access_token', data.access_token)
      localStorage.setItem('mai_user', JSON.stringify(verifiedUser))
      setToken(data.access_token); setUser(verifiedUser); setAuthOpen(false)
      setNotice(authMode === 'register' && authForm.account_type === 'seller' ? `Akun berhasil dibuat. Pengajuan seller ${sellerForm.store_name || sellerForm.business_name} menunggu pemeriksaan NIB dan admin.` : `Selamat datang, ${verifiedUser.full_name}!`)
    } catch (error) {
      const rawMessage = error instanceof Error ? error.message : ''
      const message = /failed to fetch|networkerror|load failed/i.test(rawMessage)
        ? 'Server RAMEIN belum dapat dihubungi. Periksa koneksi internet atau coba muat ulang halaman beberapa saat lagi.'
        : rawMessage || 'Pendaftaran atau login gagal. Periksa data yang diisi.'
      setNotice(message)
    }
    finally { setBusy(false) }
  }

  async function addToCart(productId: number) {
    if (!token) { setAuthOpen(true); setNotice('Silakan masuk atau daftar untuk berbelanja.'); return }
    setBusy(true)
    try {
      const data = await request('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: productId, quantity: 1 }) })
      setCart(data); setNotice('Produk berhasil ditambahkan ke keranjang.')
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Gagal menambahkan produk') }
    finally { setBusy(false) }
  }

  async function toggleWishlist(productId: number) {
    if (!token) { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk untuk menyimpan produk favorit.'); return }
    try {
      if (wishlistIds.includes(productId)) {
        await request(`/wishlist/${productId}`, { method: 'DELETE' })
        setWishlistIds(ids => ids.filter(id => id !== productId))
        setNotice('Produk dihapus dari wishlist.')
      } else {
        await request(`/wishlist/${productId}`, { method: 'POST' })
        setWishlistIds(ids => [...ids, productId])
        setNotice('Produk disimpan ke wishlist.')
      }
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Wishlist gagal diperbarui') }
  }

  async function checkout(event: FormEvent) {
    event.preventDefault(); setBusy(true)
    try {
      const createdOrder = await request('/checkout', { method: 'POST', body: JSON.stringify({ ...(selectedAddressId ? { address_id: Number(selectedAddressId) } : { shipping_address: address }), payment_method: paymentMethod, ...(voucherRedemptionCode.trim() ? { voucher_redemption_code: voucherRedemptionCode.trim() } : {}), ...(affiliateCode ? { affiliate_code: affiliateCode } : {}) }) }) as Order
      const [cartData, orderData] = await Promise.all([request('/cart'), request('/orders')])
      setCart(cartData); setOrders(orderData); setAddress(''); setVoucherRedemptionCode(''); if (affiliateCode) { window.sessionStorage.removeItem('ramein_affiliate_code'); setAffiliateCode(''); } setPaymentMethod('bank_transfer'); setCartOpen(false); setOrdersOpen(true)
      if (createdOrder.payment_method !== 'cod') {
        try {
          const payment = await request(`/orders/${encodeURIComponent(createdOrder.order_number)}/payment-gateway`, { method: 'POST' }) as { redirect_url: string }
          window.location.assign(payment.redirect_url)
          return
        } catch (paymentError) {
          if (createdOrder.payment_method === 'bank_transfer') setManualTransferFallbacks(current => [...new Set([...current, createdOrder.order_number])])
          setNotice(`Pesanan ${createdOrder.order_number} sudah dibuat, tetapi sesi pembayaran online belum tersedia. Jika memilih transfer bank, gunakan konfirmasi transfer manual di detail pesanan setelah transfer ke rekening resmi yang diberikan admin.`)
          return
        }
      }
      setNotice(`Pesanan COD ${createdOrder.order_number} berhasil dibuat. Pembayaran dilakukan kepada kurir saat barang diterima.`)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Checkout gagal') }
    finally { setBusy(false) }
  }

  async function payOrder(orderNumber: string) {
    setBusy(true)
    try {
      const payment = await request(`/orders/${encodeURIComponent(orderNumber)}/payment-gateway`, { method: 'POST' }) as { redirect_url: string }
      window.location.assign(payment.redirect_url)
    } catch (error) {
      if (orders.find(order => order.order_number === orderNumber)?.payment_method === 'bank_transfer') setManualTransferFallbacks(current => [...new Set([...current, orderNumber])])
      setNotice(error instanceof Error ? error.message : 'Sesi pembayaran gagal dibuat. Untuk transfer bank, konfirmasi manual tersedia di detail pesanan.')
    } finally {
      setBusy(false)
    }
  }

  async function confirmDelivery(orderNumber: string) {
    if (!window.confirm('Konfirmasi bahwa seluruh barang pada pesanan ini sudah diterima?')) return
    setBusy(true)
    try {
      await request(`/orders/${encodeURIComponent(orderNumber)}/confirm-delivery`, { method: 'POST' })
      setOrders(await request('/orders'))
      setNotice('Penerimaan pesanan berhasil dikonfirmasi.')
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Konfirmasi penerimaan gagal')
    } finally {
      setBusy(false)
    }
  }

  async function cancelOrder(orderNumber: string) {
    if (!window.confirm('Batalkan pesanan ini? Stok akan dikembalikan jika pesanan masih memenuhi syarat pembatalan.')) return
    setBusy(true)
    try {
      await request(`/orders/${encodeURIComponent(orderNumber)}/cancel`, { method: 'POST' })
      setOrders(await request('/orders'))
      setNotice('Pesanan berhasil dibatalkan.')
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Pembatalan pesanan gagal')
    } finally {
      setBusy(false)
    }
  }

  async function loadOrderHistory(orderNumber: string) {
    setHistoryLoading(orderNumber)
    try {
      const history = asArray<OrderHistory>(await request(`/orders/${encodeURIComponent(orderNumber)}/history`))
      setOrderHistory(current => ({ ...current, [orderNumber]: history }))
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Riwayat pesanan gagal dimuat')
    } finally {
      setHistoryLoading(null)
    }
  }

  async function removeCartItem(productId: number) {
    try { await request(`/cart/items/${productId}`, { method: 'DELETE' }); setCart(await request('/cart')) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Gagal menghapus item') }
  }

  async function applySeller(event: FormEvent) {
    event.preventDefault(); setBusy(true)
    try {
      await request('/seller/legal-profile', { method: 'PUT', body: JSON.stringify({
        nib_number: sellerForm.nib_number,
        business_entity_type: sellerForm.business_entity_type,
        kbli_code: sellerForm.kbli_code,
        business_address: sellerForm.business_address,
      }) })
      let existingApplication: { status?: string } | null = null
      try {
        existingApplication = await request('/seller/applications/me') as { status?: string }
      } catch (lookupError) {
        if (!(lookupError instanceof Error) || !/not found|404/i.test(lookupError.message)) throw lookupError
      }
      let applicationStatus = existingApplication?.status || 'pending'
      if (!existingApplication || existingApplication.status === 'rejected') {
        const data = await request('/seller/applications', { method: 'POST', body: JSON.stringify({
          business_name: sellerForm.business_name,
          store_name: sellerForm.store_name || sellerForm.business_name,
          contact_phone: sellerForm.contact_phone,
          description: sellerForm.description,
          product_categories: sellerForm.product_categories.split(',').map(v => v.trim()).filter(Boolean),
          mall_opt_in: sellerForm.mall_opt_in,
          homepage_ads_opt_in: sellerForm.homepage_ads_opt_in,
          game_promotion_opt_in: sellerForm.game_promotion_opt_in,
          event_interests: sellerForm.event_interests,
        }) })
        applicationStatus = data.status
      }
      setSellerOpen(false); setNotice(`Data NIB berhasil dikirim. Status pengajuan seller: ${applicationStatus}. Admin dapat memeriksa NIB pada dashboard sebelum menyetujui seller.`)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Pengajuan gagal') }
    finally { setBusy(false) }
  }

  function logout() {
    setAccountCenterOpen(false)
    localStorage.removeItem('mai_access_token'); localStorage.removeItem('mai_user')
    setToken(''); setUser(null); setOrders([]); setWishlistIds([]); setReferralProfile(null); setBuyerRewards(null); setCart({ items: [], total_quantity: 0, total_amount_idr: 0 })
    setNotice('Kamu sudah keluar dari akun.')
  }

  return (
    <main className="min-h-screen bg-mai-cream pb-20 text-slate-900">
      <div className="bg-gradient-to-r from-[#F04438] via-[#FF6B2E] to-[#F5B700] px-4 py-2 text-center text-xs font-bold tracking-wide text-white">Yuk, Ramein! · Belanja makin seru, semua ikut tumbuh</div>
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-3 py-2.5 sm:gap-4 sm:px-6 sm:py-3 lg:px-8">
          <a href="#" aria-label="RAMEIN by MAI Solution Hub" className="flex shrink-0 items-center"><RameinBrand compact /></a>
          <form onSubmit={e => { e.preventDefault(); void loadProducts() }} className="hidden flex-1 items-center rounded-full border border-slate-200 bg-slate-50 px-4 py-2.5 md:flex">
            <Search size={18} className="text-slate-400" /><input aria-label="Cari produk" value={query} onChange={e => setQuery(e.target.value)} placeholder="Cari produk, brand, atau toko..." className="ml-3 w-full bg-transparent text-sm outline-none" />
          </form>
          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            {user ? <><span className="hidden text-sm font-semibold text-slate-600 sm:block">Hai, {user.full_name.split(' ')[0]}</span><button type="button" onClick={() => { const next = !accountCenterOpen; setAccountCenterOpen(next); setActivePage(next ? "account" : "home"); window.scrollTo({ top: 0, behavior: "smooth" }); }} className="rounded-full border px-3 py-2 text-sm font-bold text-mai-forest">Akun</button><button onClick={logout} aria-label="Keluar" className="rounded-full border p-2.5"><LogOut size={18}/></button></> : <button onClick={() => { setNotice(''); setAuthMode('login'); setAuthOpen(true) }} className="rounded-full px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100">Masuk</button>}
            <button onClick={() => { setNotice(''); setAuthMode('register'); setAuthOpen(true) }} className="rounded-full bg-gradient-to-r from-[#FF6B2E] to-[#F04438] px-4 py-2.5 text-sm font-bold text-white shadow-md shadow-orange-200 transition hover:-translate-y-0.5 hover:shadow-lg">Daftar</button>
            <button onClick={() => setCartOpen(true)} aria-label="Keranjang belanja" className="relative rounded-full border border-slate-200 p-2.5 text-mai-forest"><ShoppingBag size={19}/><span className="absolute -right-1 -top-1 rounded-full bg-mai-lime px-1.5 text-[10px] font-bold">{cart.total_quantity}</span></button>
          </div>
        </div>
        <div className="px-4 pb-3 md:hidden"><form onSubmit={e => { e.preventDefault(); void loadProducts() }} className="flex items-center rounded-full border bg-slate-50 px-4 py-2"><Search size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Cari produk..." className="ml-2 w-full bg-transparent text-sm outline-none"/></form></div>
      </header>

      <nav aria-label="Menu cepat RAMEIN" className="sticky top-[62px] z-10 border-b border-orange-100 bg-[#FFF9F0]/95 px-3 py-2 backdrop-blur sm:top-[68px]">
        <div className="mx-auto flex max-w-7xl items-center justify-around gap-2 overflow-x-auto">
          {[
            { label: 'Jelajah', emoji: '🌈', href: '#kategori' },
            { label: 'Produk', emoji: '🛍️', href: '#produk' },
            { label: 'Game', emoji: '🎮', href: '#ramein-games' },
            { label: 'Hadiah', emoji: '🎁', href: '#ramein-rewards' },
            ...(user && user.role !== 'admin' ? [{ label: 'Ulasan', emoji: '⭐', href: '#buyer-reviews' }] : []),
          ].map(item => <a key={item.label} href={item.href} onClick={event => { if (['Jelajah', 'Produk'].includes(item.label)) { event.preventDefault(); setActivePage('catalog'); setAccountCenterOpen(false); window.scrollTo({ top: 0, behavior: 'smooth' }); } else if (['Game', 'Hadiah', 'Ulasan'].includes(item.label)) { event.preventDefault(); if (!user) { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk untuk mengakses fitur akun RAMEIN.'); } else { setAccountCenterOpen(true); setActivePage('account'); const target = item.label === 'Game' ? 'ramein-games' : item.label === 'Hadiah' ? 'ramein-rewards' : 'buyer-reviews'; window.setTimeout(() => document.getElementById(target)?.scrollIntoView({ behavior: 'smooth' }), 0); } } }} className="flex min-w-[66px] flex-col items-center gap-0.5 rounded-2xl px-3 py-1.5 text-[11px] font-extrabold text-slate-700 transition hover:-translate-y-0.5 hover:bg-orange-100 focus:outline-none focus:ring-2 focus:ring-orange-300">
            <span aria-hidden="true" className="text-2xl leading-7">{item.emoji}</span><span>{item.label}</span>
          </a>)}
          <button type="button" onClick={() => setAcademyOpen(true)} className="flex min-w-[66px] flex-col items-center gap-0.5 rounded-2xl px-3 py-1.5 text-[11px] font-extrabold text-slate-700 transition hover:-translate-y-0.5 hover:bg-orange-100 focus:outline-none focus:ring-2 focus:ring-orange-300">
            <span aria-hidden="true" className="text-2xl leading-7">🎓</span><span>Academy</span>
          </button>
          <button type="button" onClick={() => setCartOpen(true)} className="flex min-w-[66px] flex-col items-center gap-0.5 rounded-2xl px-3 py-1.5 text-[11px] font-extrabold text-slate-700 transition hover:-translate-y-0.5 hover:bg-orange-100 focus:outline-none focus:ring-2 focus:ring-orange-300">
            <span aria-hidden="true" className="text-2xl leading-7">🧺</span><span>Keranjang</span>
          </button>
        </div>
      </nav>

      <nav aria-label="Modul utama RAMEIN" className="sticky top-[110px] z-10 mx-auto flex max-w-7xl gap-2 overflow-x-auto border-b border-orange-100 bg-white/95 px-3 py-2 backdrop-blur">
        {([['home','Beranda'],['catalog','Jelajah & Produk'],['seller','Seller & Bisnis'],...(user ? [['account','Pusat Akun']] : [])] as [string,string][]).map(([key,label]) => <button key={key} type="button" aria-current={activePage === key ? 'page' : undefined} onClick={() => { if (key === 'account' && !user) { setAuthMode('login'); setAuthOpen(true); return; } setActivePage(key as typeof activePage); setAccountCenterOpen(key === 'account'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} className={'shrink-0 rounded-full px-4 py-2 text-xs font-bold ' + (activePage === key ? 'bg-mai-forest text-white' : 'border border-orange-100 bg-white text-mai-forest')}>{label}</button>)}
      </nav>
      <CourierReputationPanel request={request} />

      {user && accountCenterOpen && <div style={{ display: activePage === 'account' ? undefined : 'none' }}><section className="mx-auto mt-4 flex max-w-7xl items-center justify-between gap-3 rounded-2xl border border-orange-200 bg-white px-4 py-4 shadow-sm"><div><p className="text-xs font-bold uppercase tracking-widest text-orange-600">Pusat akun RAMEIN</p><h2 className="text-xl font-black text-mai-forest">{user.role === 'admin' ? 'Admin Center' : user.role === 'seller' ? 'Seller Center' : 'Akun & aktivitas saya'}</h2><p className="mt-1 text-xs text-slate-500">Kelola aktivitas akun dari area terpisah, tidak bercampur dengan beranda belanja.</p></div><button type="button" onClick={() => { setAccountCenterOpen(false); setActivePage("home"); }} className="rounded-full border px-4 py-2 text-sm font-bold text-mai-forest">Tutup</button></section><nav aria-label="Navigasi pusat akun" className="mx-auto mt-3 flex max-w-7xl flex-wrap gap-2 px-4 pb-2">{(user.role === 'admin' ? [['admin-overview','Ringkasan'],['admin-users','Pengguna'],['admin-orders','Pesanan'],['admin-payment-core','Pembayaran'],['admin-cases','Sengketa'],['admin-seller-applications','Pengajuan seller'],['admin-nib','Legalitas'],['admin-payouts','Pencairan'],['admin-seller-programs','Program'],['account-affiliate','Afiliasi'],['account-admin-rewards','Kelola reward'],['account-admin-cashouts','Pencairan poin'],['account-admin-games','Kampanye game'],['account-admin-external-ads','Iklan & Slot'],['account-support','Bantuan']] : user.role === 'seller' ? [['seller-programs','Program'],['seller-products','Produk'],['seller-orders','Pesanan'],['seller-cases','Komplain'],['seller-wallet','Saldo'],['seller-bank-account','Rekening'],['account-logistics','Pengiriman'],['account-ads','Iklan'],['account-support','Bantuan'],['buyer-addresses','Alamat'],['buyer-shipping','Riwayat belanja'],['buyer-reviews','Ulasan'],['ramein-games','Misi & Game'],['ramein-rewards','Reward']] : [['buyer-addresses','Alamat'],['buyer-shipping','Pengiriman'],['buyer-reviews','Ulasan'],['ramein-games','Misi'],['ramein-rewards','Reward'],['account-support','Bantuan']]).map(([target,label]) => <a key={target} href={`#${target}`} className="shrink-0 rounded-full border border-orange-100 bg-white px-3 py-2 text-xs font-bold text-mai-forest hover:bg-orange-50">{label}</a>)}</nav>{user.role === 'admin' && <div id="account-logistics-review"><AdminLogisticsReviewCenter request={request} notify={setNotice} /></div>}{user.role !== 'admin' && <><div id="buyer-addresses"><BuyerAddressBook request={request} notify={setNotice} /></div><div id="buyer-reviews"><BuyerExperienceReview request={request} notify={setNotice} /></div><div id="buyer-shipping"><BuyerShipmentTracking request={request} orders={orders} notify={setNotice} /></div></>}{user.role === 'seller' && <div id="account-logistics"><SellerLogisticsCenter request={request} notify={setNotice} /></div>}<div id="account-affiliate"><AffiliateCenter request={request} products={products} notify={setNotice} role={user.role} /></div>{user.role !== 'buyer' && <div id="account-ads"><AdCampaignCenter role={user.role} request={request} notify={setNotice} /></div>}{user.role === 'admin' && <div id="account-admin-external-ads"><ExternalAdsAdminCenter request={request} notify={setNotice} /></div>}<div id="account-role-dashboard"><RoleDashboard role={user.role} request={request} notify={setNotice} /></div><div id="account-support"><SupportCenter role={user.role} request={request} notify={setNotice} /></div><div className="mx-auto mt-4 flex max-w-7xl flex-wrap items-center justify-between gap-3 rounded-2xl border border-lime-200 bg-lime-50 px-4 py-3 text-sm"><div><p className="font-bold text-mai-forest">Ajak teman bergabung ke MAI</p><p className="text-xs text-slate-600">Kode referral kamu: <strong>{referralProfile?.code || 'Memuat...'}</strong> · {referralProfile?.referral_count ?? 0} pendaftar</p></div><button onClick={() => { if (referralProfile?.code) { void navigator.clipboard?.writeText(referralProfile.code); setNotice('Kode referral disalin.') } }} className="rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Salin kode</button></div>{user.role !== 'admin' && <section className="mx-auto mt-3 max-w-7xl rounded-2xl border border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50 px-4 py-4"><div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-3"><div className="rounded-xl bg-white p-3 text-amber-600"><Gift size={22}/></div><div><p className="font-black text-mai-forest">RAMEIN Poin</p><p className="text-xs text-slate-600">Poin masuk setelah pesanan dibayar dan kamu konfirmasi barang diterima.</p></div></div><div className="text-right"><p className="text-2xl font-black text-orange-600">{(buyerRewards?.balance_points ?? 0).toLocaleString('id-ID')}</p><p className="text-[11px] font-bold uppercase text-slate-500">Poin tersedia</p></div></div><p className="mt-2 text-[11px] text-slate-500">{buyerRewards?.earning_rule || '1 poin per Rp1.000 nilai pesanan yang memenuhi syarat.'}</p></section>}{user.role !== 'admin' && <div id="ramein-games" className="scroll-mt-24"><RameinGameCenter request={request} notify={setNotice} onBalance={points => setBuyerRewards(current => current ? { ...current, balance_points: points } : current)} /></div>}{user.role !== 'admin' && <div id="ramein-rewards" className="scroll-mt-24"><BuyerRewardsCenter request={request} notify={setNotice} onBalance={points => setBuyerRewards(current => current ? { ...current, balance_points: points } : current)} /></div>}{user.role !== 'admin' && <BuyerRewardCashout request={request} notify={setNotice} onBalance={points => setBuyerRewards(current => current ? { ...current, balance_points: points } : current)} />}{user.role === 'admin' && <><div id="account-admin-rewards"><AdminRewardsManager request={request} notify={setNotice} /></div><div id="account-admin-cashouts"><AdminRewardCashouts request={request} notify={setNotice} /></div><div id="account-admin-games"><AdminGameCampaignManager request={request} notify={setNotice} /></div></>}</div>}

      {notice && <div role="status" className="mx-auto mt-4 flex max-w-7xl items-center justify-between rounded-xl border border-mai-green/20 bg-white px-4 py-3 text-sm text-mai-forest shadow-sm"><span>{notice}</span><button onClick={() => setNotice('')} aria-label="Tutup notifikasi"><X size={16}/></button></div>}

      <section className="relative isolate overflow-hidden bg-gradient-to-br from-[#FFF4DF] via-[#FFF9F0] to-[#E9F8E6]" style={{ display: activePage === "home" ? undefined : "none" }}>
        <div className="pointer-events-none absolute -left-24 top-10 h-64 w-64 rounded-full bg-[#FFD447]/35 blur-3xl"/>
        <div className="pointer-events-none absolute -right-20 bottom-0 h-72 w-72 rounded-full bg-[#FF713D]/20 blur-3xl"/>
        <div className="relative mx-auto grid max-w-7xl gap-8 px-4 py-9 sm:px-6 sm:py-12 md:grid-cols-[1.02fr_0.98fr] md:items-center lg:px-8 lg:py-16">
          <div className="relative z-10">
            <span className="inline-flex rotate-[-2deg] items-center gap-2 rounded-full border border-orange-200 bg-white px-4 py-2 text-[11px] font-black uppercase tracking-wider text-[#D94B2B] shadow-sm"><Sparkles size={14}/> Belanja · Temukan · Dukung Lokal</span>
            <h1 className="mt-5 max-w-2xl text-[2.55rem] font-black leading-[1.02] tracking-[-0.045em] text-[#183B59] sm:text-5xl lg:text-[3.65rem]">Belanja makin <span className="relative inline-block text-[#F04438]">seru!<span className="absolute -bottom-1 left-0 h-2 w-full -rotate-2 rounded-full bg-[#FFD447]"/></span><br/>Semua ikut <span className="text-[#2DBE69]">tumbuh.</span></h1>
            <p className="mt-5 max-w-xl text-sm leading-6 text-slate-600 sm:text-base sm:leading-7">Temukan produk unik dari usaha lokal, jelajahi toko favorit, dan nikmati pengalaman belanja yang lebih menyenangkan bersama RAMEIN.</p>
            <div className="mt-7 flex flex-wrap gap-3"><a href="#produk" className="inline-flex items-center gap-2 rounded-full bg-gradient-to-r from-[#FF6B2E] to-[#F04438] px-6 py-3.5 text-sm font-black text-white shadow-lg shadow-orange-200 transition hover:-translate-y-1">Yuk, belanja <ArrowRight size={17}/></a><button onClick={() => user ? setSellerOpen(true) : setAuthOpen(true)} className="inline-flex items-center gap-2 rounded-full border-2 border-[#FF8A3D] bg-white px-6 py-3.5 text-sm font-bold text-[#183B59] shadow-sm transition hover:-translate-y-1 hover:bg-orange-50"><Store size={17}/> Mulai berjualan</button></div>
            <div className="mt-7 flex flex-wrap gap-3 text-xs font-semibold text-slate-500"><span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-2"><Truck size={15} className="text-[#2DBE69]"/> Pilihan pengiriman</span><span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-2"><Heart size={15} className="text-[#F04438]"/> Dukung seller lokal</span></div>
          </div>
          <div className="relative mx-auto w-full max-w-xl py-5 sm:py-8">
            <div className="absolute inset-5 rotate-[-5deg] rounded-[2.5rem] bg-[#FFD447] shadow-xl"/>
            <div className="relative overflow-hidden rounded-[2.3rem] bg-gradient-to-br from-[#FFB21C] via-[#FF6B2E] to-[#E83E35] p-6 text-white shadow-2xl shadow-orange-200 sm:p-8">
              <div className="absolute -right-10 -top-14 h-52 w-52 rounded-full border-[24px] border-white/15"/>
              <div className="absolute -bottom-20 -left-10 h-56 w-56 rounded-full bg-[#D7F36B]/30 blur-2xl"/>
              <div className="relative z-10 flex items-start justify-between gap-3"><span className="rounded-full bg-white/20 px-3 py-1.5 text-[10px] font-black tracking-widest">RAMEIN! MARKETPLACE</span><span className="rotate-6 rounded-2xl bg-[#D7F36B] px-3 py-2 text-xs font-black text-[#183B59] shadow-lg">LET'S GO!</span></div>
              <div className="relative z-10 my-8 rounded-3xl bg-white px-5 py-6 text-center shadow-xl sm:my-10 sm:px-7"><div className="flex justify-center"><RameinBrand/></div><p className="mt-4 text-sm font-black text-[#183B59]">Temukan hal seru setiap hari!</p><p className="mt-1 text-xs text-slate-500">Belanja produk lokal dan dukung usaha Indonesia</p></div>
              <div className="relative z-10 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-2xl bg-white/20 p-3 backdrop-blur"><ShoppingBag className="mx-auto" size={23}/><p className="mt-1 text-[10px] font-bold">Belanja</p></div>
                <button type="button" onClick={() => { if (!user || user.role === 'admin') { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk dengan akun pembeli atau seller untuk mengakses Misi & Game.'); return; } setAccountCenterOpen(true); setActivePage('account'); window.setTimeout(() => document.getElementById('ramein-games')?.scrollIntoView({ behavior: 'smooth' }), 0); }} className="rounded-2xl bg-white/20 p-3 text-white backdrop-blur transition hover:bg-white/30 focus:outline-none focus:ring-2 focus:ring-white"><Gamepad2 className="mx-auto" size={23}/><p className="mt-1 text-[10px] font-bold">Misi seru</p></button>
                <button type="button" onClick={() => { if (!user || user.role === 'admin') { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk dengan akun pembeli atau seller untuk mengakses Poin & Voucher.'); return; } setAccountCenterOpen(true); setActivePage('account'); window.setTimeout(() => document.getElementById('ramein-rewards')?.scrollIntoView({ behavior: 'smooth' }), 0); }} className="rounded-2xl bg-white/20 p-3 text-white backdrop-blur transition hover:bg-white/30 focus:outline-none focus:ring-2 focus:ring-white"><Gift className="mx-auto" size={23}/><p className="mt-1 text-[10px] font-bold">Reward</p></button>
              </div>
            </div>
            <div className="absolute -left-2 top-1 rounded-2xl bg-white p-3 shadow-xl sm:-left-5"><TicketPercent size={25} className="text-[#F04438]"/><p className="mt-1 text-[10px] font-black text-[#183B59]">Promo seru</p></div>
            <div className="absolute -bottom-1 -right-1 rotate-3 rounded-2xl bg-[#D7F36B] px-4 py-3 shadow-xl sm:-right-4"><Users size={23} className="mx-auto text-[#183B59]"/><p className="mt-1 text-[10px] font-black text-[#183B59]">Semua ikut tumbuh</p></div>
          </div>
        </div>
      </section>

      <section className="relative z-10 mx-auto -mt-1 max-w-7xl px-4 pb-7 sm:px-6 lg:px-8" style={{ display: activePage === "home" ? undefined : "none" }}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <a href="#produk" className="group flex items-center gap-3 rounded-2xl border border-orange-100 bg-white p-4 shadow-md shadow-orange-100/60 transition hover:-translate-y-1 hover:shadow-lg"><span className="rounded-xl bg-orange-100 p-2.5 text-[#F04438]"><ShoppingBag size={22}/></span><span><strong className="block text-xs font-black text-[#183B59] sm:text-sm">Belanja mudah</strong><small className="text-[10px] text-slate-500">Produk pilihan</small></span></a>
          <button type="button" onClick={() => { if (!user || user.role === 'admin') { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk dengan akun pembeli atau seller untuk mengakses Misi & Game.'); return; } setAccountCenterOpen(true); setActivePage('account'); window.setTimeout(() => document.getElementById('ramein-games')?.scrollIntoView({ behavior: 'smooth' }), 0); }} className="flex items-center gap-3 rounded-2xl border border-blue-100 bg-white p-4 text-left shadow-md shadow-blue-100/60 transition hover:-translate-y-1 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-blue-300"><span className="rounded-xl bg-blue-100 p-2.5 text-blue-600"><Gamepad2 size={22}/></span><span><strong className="block text-xs font-black text-[#183B59] sm:text-sm">Misi & game</strong><small className="text-[10px] text-slate-500">Main dan kumpulkan poin</small></span></button>
          <button type="button" onClick={() => { if (!user || user.role === 'admin') { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk dengan akun pembeli atau seller untuk mengakses Poin & Voucher.'); return; } setAccountCenterOpen(true); setActivePage('account'); window.setTimeout(() => document.getElementById('ramein-rewards')?.scrollIntoView({ behavior: 'smooth' }), 0); }} className="flex items-center gap-3 rounded-2xl border border-green-100 bg-white p-4 text-left shadow-md shadow-green-100/60 transition hover:-translate-y-1 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-green-300"><span className="rounded-xl bg-green-100 p-2.5 text-green-600"><Gift size={22}/></span><span><strong className="block text-xs font-black text-[#183B59] sm:text-sm">Reward & diskon</strong><small className="text-[10px] text-slate-500">Poin & voucher</small></span></button>
          <a href="#seller" className="group flex items-center gap-3 rounded-2xl border border-purple-100 bg-white p-4 shadow-md shadow-purple-100/60 transition hover:-translate-y-1 hover:shadow-lg"><span className="rounded-xl bg-purple-100 p-2.5 text-purple-600"><Users size={22}/></span><span><strong className="block text-xs font-black text-[#183B59] sm:text-sm">Komunitas seller</strong><small className="text-[10px] text-slate-500">Gabung bersama</small></span></a>
          <a href="#ramein-business-hub" className="group flex items-center gap-3 rounded-2xl border border-lime-100 bg-white p-4 shadow-md shadow-lime-100/60 transition hover:-translate-y-1 hover:shadow-lg"><span className="rounded-xl bg-lime-100 p-2.5 text-lime-700"><BookOpen size={22}/></span><span><strong className="block text-xs font-black text-[#183B59] sm:text-sm">Academy & B2B</strong><small className="text-[10px] text-slate-500">Belajar dan bermitra</small></span></a>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 pt-7 sm:px-6 lg:px-8" style={{ display: activePage === "catalog" ? undefined : "none" }}><a href="#produk" aria-label="Jelajahi produk RAMEIN" className="block overflow-hidden rounded-3xl shadow-sm transition hover:shadow-lg"><img src="/assets/banners/ramein-hero.svg" alt="Belanja lokal, Ramein! Temukan produk favorit dari usaha lokal Indonesia." fetchPriority="high" className="h-auto w-full"/></a><div className="mt-4 overflow-hidden rounded-2xl"><img src="/assets/banners/reward-missions.svg" alt="Main dan kumpulkan poin di RAMEIN" loading="lazy" className="h-auto w-full"/></div></section>

      <section id="kategori" className="scroll-mt-32 border-y border-orange-100 bg-gradient-to-b from-[#FFF9EF] to-white py-8" style={{ display: activePage === "catalog" ? undefined : "none" }}><div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8"><div className="mb-5 flex items-end justify-between gap-3"><div><p className="text-[10px] font-black uppercase tracking-[.2em] text-orange-500">Pilih favoritmu</p><h2 className="mt-1 text-xl font-black text-mai-forest sm:text-2xl">Jelajahi kategori</h2><p className="mt-1 text-xs text-slate-500">Ada banyak keseruan di setiap sudut RAMEIN!</p></div><span className="text-xs text-slate-400">{categories.length} kategori</span></div><div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8">{categories.map(item => <button key={item} onClick={() => setCategory(item)} aria-pressed={category === item} className={`group flex min-w-0 flex-col items-center rounded-2xl border p-2 text-center transition hover:-translate-y-1 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-orange-300 ${category === item ? 'border-orange-400 bg-orange-50 shadow-md ring-1 ring-orange-200' : 'border-orange-100 bg-white hover:border-orange-300'}`}><img src={categoryArtwork(item)} alt={`Ilustrasi kategori ${item}`} loading="lazy" className="mb-2 aspect-square w-full max-w-[104px] rounded-2xl object-cover shadow-sm transition group-hover:rotate-2"/><span className={`line-clamp-2 text-xs font-extrabold ${category === item ? 'text-orange-700' : 'text-slate-700'}`}>{item}</span></button>)}</div></div></section>

      <HomepageAdStrip request={request} onOpen={(slug) => { const match = products.find(p => p.slug === slug); if (match) setSelectedProduct(match); else void request(`/products/${encodeURIComponent(slug)}`, { headers: {} }).then(setSelectedProduct).catch(() => setNotice('Detail produk promosi tidak dapat dimuat.')) }} />
      <LiveExternalAds request={request} placement="external_homepage" />
      <LiveExternalAds request={request} placement="external_campaign" />
      <PublicAdvertiserBooking request={request} notify={setNotice} />
      <section id="produk" className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16" style={{ display: activePage === "catalog" ? undefined : "none" }}>
        <LiveExternalAds request={request} placement="external_category" />
        <div className="mb-7 flex items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-widest text-mai-green">Katalog langsung</p><h2 className="mt-2 text-2xl font-black text-mai-forest sm:text-3xl">Temukan produk pilihan</h2><p className="mt-2 text-sm text-slate-500">Temukan produk pilihan dari seller dan usaha lokal Indonesia.</p></div><button onClick={() => { setCategory('Semua'); setQuery(''); }} className="text-sm font-bold text-mai-green">Reset filter</button></div>
        {products.length ? <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-4 md:gap-5">{products.map(product => <article key={product.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white transition hover:-translate-y-1 hover:shadow-lg"><div className="relative flex aspect-[4/3] items-center justify-center overflow-hidden bg-gradient-to-br from-[#FFF0D8] via-[#FFE8D6] to-[#E8F8DC]">{product.image_url ? <img src={product.image_url} alt={product.name} loading="lazy" className="h-full w-full object-cover"/> : <img src={categoryArtwork(product.category_name)} alt={product.category_name} loading="lazy" className="h-full w-full object-cover"/>}<span className="absolute left-3 top-3 rounded-full bg-white/90 px-2.5 py-1 text-[10px] font-bold text-mai-forest">{product.category_name}</span><button aria-label={wishlistIds.includes(product.id) ? "Hapus dari wishlist" : "Simpan produk"} onClick={() => void toggleWishlist(product.id)} className={`absolute right-3 top-3 rounded-full bg-white/90 p-2 ${wishlistIds.includes(product.id) ? "text-rose-600" : "text-slate-500"}`}><Heart size={15} fill={wishlistIds.includes(product.id) ? "currentColor" : "none"}/></button></div><div className="p-3 sm:p-4"><button onClick={() => setSelectedProduct(product)} className="line-clamp-2 min-h-10 text-left text-sm font-bold text-slate-800 hover:text-mai-green">{product.name}</button><p className="mt-2 text-sm font-extrabold text-mai-green">{money(product.price_idr)}</p><p className="mt-1 text-xs text-slate-400">Stok: {product.stock_quantity}</p><button disabled={busy || product.stock_quantity < 1} onClick={() => void addToCart(product.id)} className="mt-3 w-full rounded-full bg-gradient-to-r from-[#FF6B2E] to-[#F04438] px-3 py-2.5 text-xs font-bold text-white shadow-sm shadow-orange-100 transition hover:brightness-105 disabled:opacity-40">Tambah ke keranjang</button></div></article>)}</div> : <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center"><ShoppingBag className="mx-auto text-slate-300" size={34}/><p className="mt-3 text-sm font-bold text-slate-700 sm:text-base">{catalogUnavailable ? 'Katalog sedang disiapkan' : 'Belum ada produk yang ditampilkan'}</p><p className="mt-1 text-xs leading-5 text-slate-500 sm:text-sm">{catalogUnavailable ? 'Layanan katalog belum dapat dijangkau. Silakan coba kembali beberapa saat lagi.' : 'Katalog akan terisi setelah seller menerbitkan produk aktif.'}</p>{catalogUnavailable && <button onClick={() => void loadProducts()} className="mt-4 rounded-full bg-mai-forest px-4 py-2 text-xs font-bold text-white">Coba lagi</button>}</div>}
      </section>

      <div style={{ display: activePage === 'seller' ? undefined : 'none' }}><BusinessHub role={user?.role || 'guest'} authenticated={Boolean(user)} request={request} notify={setNotice} onLogin={() => { setAuthMode('login'); setAuthOpen(true); }} /></div>

      <section id="seller" className="bg-gradient-to-r from-[#FFF0A8] via-[#E9F8B8] to-[#D8F6C5]" style={{ display: activePage === "seller" ? undefined : "none" }}><div className="mx-auto flex max-w-7xl flex-col gap-5 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8"><div><p className="text-xs font-bold uppercase tracking-widest text-mai-green">Untuk pelaku usaha</p><h2 className="mt-2 text-2xl font-black text-mai-forest">Punya produk? Ramein peluang usahamu!</h2><p className="mt-2 max-w-xl text-sm leading-6 text-slate-600">Buka toko digital, temukan pelanggan baru, dan kembangkan usahamu bersama RAMEIN.</p></div><button onClick={() => user ? setSellerOpen(true) : setAuthOpen(true)} className="inline-flex shrink-0 items-center gap-2 rounded-full bg-gradient-to-r from-[#FF6B2E] to-[#F04438] px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-orange-200 transition hover:-translate-y-0.5">Ajukan menjadi seller <ArrowRight size={16}/></button></div></section>
      <footer className="bg-mai-forest px-4 py-8 text-white sm:px-6 lg:px-8"><div className="mx-auto flex max-w-7xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-center gap-3"><RameinMark size={42}/><div><p className="text-xl font-black tracking-tight">RAMEIN<span className="text-mai-lime">!</span></p><p className="mt-0.5 text-xs text-white/70">by MAI Solution Hub</p></div></div><p className="text-xs text-white/50">© {new Date().getFullYear()} MAI Solution Hub. All rights reserved.</p></div></footer>

      {authOpen && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"><div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl"><div className="mb-5 flex items-center justify-between"><h2 className="text-xl font-black text-mai-forest">{authMode === 'login' ? 'Masuk ke RAMEIN' : 'Buat akun RAMEIN'}</h2><button onClick={() => setAuthOpen(false)}><X/></button></div>{notice && <div role="alert" className="mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm leading-5 text-rose-800">{notice}</div>}<div className="mb-4 flex rounded-full bg-slate-100 p-1"><button onClick={() => { setNotice(''); setAuthMode('login') }} className={`flex-1 rounded-full py-2 text-sm font-bold ${authMode === 'login' ? 'bg-white shadow' : ''}`}>Masuk</button><button onClick={() => { setNotice(''); setAuthMode('register') }} className={`flex-1 rounded-full py-2 text-sm font-bold ${authMode === 'register' ? 'bg-white shadow' : ''}`}>Daftar</button></div><form onSubmit={e => void submitAuth(e)} className="space-y-3">{authMode === 'register' && <><div className="grid grid-cols-2 gap-2"><button type="button" onClick={() => setAuthForm({...authForm,account_type:'buyer'})} className={`rounded-xl border px-3 py-3 text-sm font-bold ${authForm.account_type === 'buyer' ? 'border-mai-forest bg-lime-50 text-mai-forest' : 'text-slate-500'}`}>Daftar sebagai Buyer</button><button type="button" onClick={() => setAuthForm({...authForm,account_type:'seller'})} className={`rounded-xl border px-3 py-3 text-sm font-bold ${authForm.account_type === 'seller' ? 'border-mai-forest bg-lime-50 text-mai-forest' : 'text-slate-500'}`}>Daftar sebagai Seller</button></div><input required minLength={2} value={authForm.full_name} onChange={e => setAuthForm({...authForm,full_name:e.target.value})} placeholder="Nama lengkap" className="w-full rounded-xl border px-4 py-3 text-sm"/><input required type="tel" value={authForm.phone} onChange={e => setAuthForm({...authForm,phone:e.target.value})} placeholder="Nomor HP / WhatsApp" className="w-full rounded-xl border px-4 py-3 text-sm"/><div className="grid grid-cols-2 gap-2"><label className="text-xs font-semibold text-slate-600">Tanggal lahir<input type="date" value={authForm.birth_date} onChange={e => setAuthForm({...authForm,birth_date:e.target.value})} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm"/></label><label className="text-xs font-semibold text-slate-600">Jenis kelamin<select value={authForm.gender} onChange={e => setAuthForm({...authForm,gender:e.target.value})} className="mt-1 w-full rounded-xl border bg-white px-3 py-3 text-sm"><option value="prefer_not_to_say">Tidak ingin menyebutkan</option><option value="male">Laki-laki</option><option value="female">Perempuan</option></select></label></div>{authForm.account_type === 'seller' && <div className="max-h-64 space-y-2 overflow-y-auto rounded-xl border border-orange-200 bg-orange-50 p-3"><p className="text-sm font-bold text-mai-forest">Data awal toko dan legalitas seller</p><input required value={sellerForm.business_name} onChange={e => setSellerForm({...sellerForm,business_name:e.target.value})} placeholder="Nama usaha sesuai legalitas" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><input required value={sellerForm.store_name} onChange={e => setSellerForm({...sellerForm,store_name:e.target.value})} placeholder="Nama toko yang tampil di RAMEIN" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><input required value={sellerForm.product_categories} onChange={e => setSellerForm({...sellerForm,product_categories:e.target.value})} placeholder="Produk yang dijual (contoh: Fashion, Makanan)" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><input required inputMode="numeric" pattern="[0-9]{13}" maxLength={13} value={sellerForm.nib_number} onChange={e => setSellerForm({...sellerForm,nib_number:e.target.value.replace(/\D/g,'').slice(0,13)})} placeholder="NIB 13 digit" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><select value={sellerForm.business_entity_type} onChange={e => setSellerForm({...sellerForm,business_entity_type:e.target.value})} className="w-full rounded-lg border bg-white px-3 py-2.5 text-sm"><option value="perorangan">Usaha perorangan</option><option value="pt">PT</option><option value="cv">CV</option><option value="koperasi">Koperasi</option><option value="lainnya">Lainnya</option></select><input required minLength={5} value={sellerForm.kbli_code} onChange={e => setSellerForm({...sellerForm,kbli_code:e.target.value.replace(/\D/g,'').slice(0,10)})} placeholder="Kode KBLI" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><textarea required minLength={10} value={sellerForm.business_address} onChange={e => setSellerForm({...sellerForm,business_address:e.target.value})} placeholder="Alamat kegiatan usaha" className="w-full rounded-lg border px-3 py-2.5 text-sm"/><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.mall_opt_in} onChange={e => setSellerForm({...sellerForm,mall_opt_in:e.target.checked})}/> Minat mengikuti program RAMEIN Mall (kurasi toko pilihan)</label><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.homepage_ads_opt_in} onChange={e => setSellerForm({...sellerForm,homepage_ads_opt_in:e.target.checked})}/> Minat iklan produk di halaman depan</label><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.game_promotion_opt_in} onChange={e => setSellerForm({...sellerForm,game_promotion_opt_in:e.target.checked})}/> Minat promosi produk dalam game/misi</label><div className="border-t border-orange-200 pt-2"><p className="mb-2 text-xs font-bold text-slate-700">Agenda kegiatan yang diminati</p>{[['bazaar','Bazar / pameran'],['flash_sale','Flash sale / kampanye promo'],['live_shopping','Live shopping'],['seasonal_campaign','Kampanye hari besar / musiman']].map(([value,label]) => <label key={value} className="mb-1 flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.event_interests.includes(value)} onChange={e => setSellerForm({...sellerForm,event_interests:e.target.checked ? [...sellerForm.event_interests,value] : sellerForm.event_interests.filter(item => item !== value)})}/>{label}</label>)}</div><p className="text-[11px] leading-4 text-slate-500">Pilihan promosi adalah minat awal, bukan pemesanan iklan atau jaminan penayangan. Ketentuan dan biaya akan diinformasikan sebelum program berjalan.</p></div>}<p className="rounded-lg bg-slate-50 p-3 text-[11px] leading-4 text-slate-500">Username digunakan untuk login dan harus unik. Email wajib aktif untuk pemulihan akun. Jenis kelamin boleh tidak disebutkan. Nomor HP dan email belum dianggap terverifikasi sampai fitur OTP/verifikasi tersedia. Dengan mendaftar, kamu menyetujui Kebijakan Privasi dan Ketentuan Layanan.</p><input value={authForm.referral_code} onChange={e => setAuthForm({...authForm,referral_code:e.target.value.toUpperCase()})} placeholder="Kode referral (opsional)" className="w-full rounded-xl border px-4 py-3 text-sm"/></>}{authMode === 'register' ? <><input required minLength={4} maxLength={32} pattern="[A-Za-z0-9_]+" value={authForm.username} onChange={e => setAuthForm({...authForm,username:e.target.value.toLowerCase().replace(/[^a-z0-9_]/g,'').slice(0,32)})} placeholder="Username (4–32 karakter, huruf/angka/_)" className="w-full rounded-xl border px-4 py-3 text-sm"/><input required type="email" value={authForm.email} onChange={e => setAuthForm({...authForm,email:e.target.value})} placeholder="Email aktif untuk pemulihan akun" className="w-full rounded-xl border px-4 py-3 text-sm"/></> : <input required minLength={4} value={authForm.username} onChange={e => setAuthForm({...authForm,username:e.target.value})} placeholder="Username" className="w-full rounded-xl border px-4 py-3 text-sm"/>}<input required minLength={authMode === 'register' ? 10 : 1} type="password" value={authForm.password} onChange={e => setAuthForm({...authForm,password:e.target.value})} placeholder="Password (minimal 10 karakter saat daftar)" className="w-full rounded-xl border px-4 py-3 text-sm"/><button disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-full bg-mai-forest py-3 font-bold text-white disabled:opacity-50">{busy && <Loader2 className="animate-spin" size={16}/>} {authMode === 'login' ? 'Masuk' : 'Daftar sekarang'}</button></form></div></div>}

      {cartOpen && <div className="fixed inset-0 z-50 flex justify-end bg-black/40"><div className="flex h-full w-full max-w-lg flex-col bg-white p-5 shadow-2xl"><div className="flex items-center justify-between border-b pb-4"><h2 className="text-xl font-black text-mai-forest">Keranjang ({cart.total_quantity})</h2><button onClick={() => setCartOpen(false)}><X/></button></div><div className="flex-1 overflow-y-auto py-4">{cart.items.length ? cart.items.map(item => <div key={item.product_id} className="flex items-center justify-between gap-3 border-b py-3"><div><p className="font-bold">{item.product_name}</p><p className="text-sm text-slate-500">{item.quantity} × {money(item.unit_price_idr)}</p></div><div className="text-right"><p className="font-bold">{money(item.line_total_idr)}</p><button onClick={() => void removeCartItem(item.product_id)} className="text-xs text-rose-600">Hapus</button></div></div>) : <p className="py-10 text-center text-sm text-slate-500">Keranjang masih kosong.</p>}</div><div className="border-t pt-4"><div className="mb-4 flex justify-between font-black"><span>Total</span><span>{money(cart.total_amount_idr)}</span></div><form onSubmit={e => void checkout(e)} className="space-y-3">{savedAddresses.length > 0 && <label className="block text-xs font-bold text-slate-600">Pilih alamat tersimpan<select value={selectedAddressId} onChange={e => setSelectedAddressId(e.target.value)} className="mt-1 w-full rounded-xl border bg-white p-3 text-sm"><option value="">Gunakan alamat baru/manual</option>{savedAddresses.map(item => <option key={item.id} value={item.id}>{item.label} · {item.recipient_name} · {item.city}{item.is_default ? ' (Utama)' : ''}</option>)}</select></label>}{!selectedAddressId && <textarea required minLength={10} value={address} onChange={e => setAddress(e.target.value)} placeholder="Alamat pengiriman lengkap" className="w-full rounded-xl border p-3 text-sm"/>}<label className="block text-xs font-bold text-slate-600">Kode voucher hasil penukaran poin (opsional)<input value={voucherRedemptionCode} onChange={e => setVoucherRedemptionCode(e.target.value.toUpperCase())} placeholder="RV-XXXXXXXXXXXX" className="mt-1 w-full rounded-xl border p-3 text-sm font-mono"/></label><p className="text-[11px] text-slate-500">Tukar voucher terlebih dahulu di bagian RAMEIN Poin, lalu masukkan kode penukaran di sini. Diskon dan syarat minimum akan divalidasi server.</p><label className="block text-xs font-bold text-slate-600">Metode pembayaran</label><select value={paymentMethod} onChange={e => setPaymentMethod(e.target.value as typeof paymentMethod)} className="w-full rounded-xl border bg-white p-3 text-sm"><option value="bank_transfer">Transfer bank</option><option value="qris">QRIS</option><option value="ewallet">E-wallet</option><option value="cod">Bayar di tempat (COD)</option></select><button disabled={busy || !cart.items.length || !token} className="w-full rounded-full bg-mai-forest py-3 font-bold text-white disabled:opacity-40">{busy ? 'Memproses...' : 'Buat pesanan'}</button><p className="text-xs leading-5 text-slate-400">QRIS, e-wallet, dan transfer bank akan dilanjutkan ke halaman pembayaran Midtrans setelah konfigurasi merchant. COD dibayar kepada kurir saat barang diterima.</p></form></div></div></div>}

      {selectedProduct && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={() => setSelectedProduct(null)}><section role="dialog" aria-modal="true" aria-labelledby="product-detail-title" onClick={event => event.stopPropagation()} className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl"><div className="flex items-start justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-widest text-mai-green">Detail produk</p><h2 id="product-detail-title" className="mt-2 text-2xl font-black text-mai-forest">{selectedProduct.name}</h2></div><button onClick={() => setSelectedProduct(null)} aria-label="Tutup detail produk" className="rounded-full border p-2"><X size={18}/></button></div><div className="mt-5 flex aspect-[16/9] items-center justify-center overflow-hidden rounded-2xl bg-gradient-to-br from-lime-100 to-emerald-50">{selectedProduct.image_url ? <img src={selectedProduct.image_url} alt={selectedProduct.name} className="h-full w-full object-contain"/> : <img src={categoryArtwork(selectedProduct.category_name)} alt={selectedProduct.category_name} className="h-full w-full object-contain"/>}</div><div className="mt-5 flex items-center justify-between gap-3"><span className="rounded-full bg-lime-100 px-3 py-1 text-xs font-bold text-mai-forest">{selectedProduct.category_name}</span><span className="text-xs text-slate-500">Stok tersedia: {selectedProduct.stock_quantity}</span></div><p className="mt-4 text-2xl font-black text-mai-green">{money(selectedProduct.price_idr)}</p><p className="mt-3 whitespace-pre-line text-sm leading-6 text-slate-600">{selectedProduct.description || 'Deskripsi produk belum ditambahkan oleh penjual.'}</p><StoreExperienceSummary request={request} storeId={selectedProduct.store_id} /><div className="mt-6 flex gap-3"><button onClick={() => { void addToCart(selectedProduct.id); setSelectedProduct(null) }} disabled={busy || selectedProduct.stock_quantity < 1} className="flex-1 rounded-full bg-mai-forest px-5 py-3 text-sm font-bold text-white disabled:opacity-40">Tambah ke keranjang</button><button onClick={() => void toggleWishlist(selectedProduct.id)} className="rounded-full border px-4 py-3 text-sm font-bold text-mai-forest">{wishlistIds.includes(selectedProduct.id) ? 'Tersimpan' : 'Simpan'}</button></div></section></div>}

      {ordersOpen && <div className="fixed inset-0 z-50 flex justify-end bg-black/40"><div className="h-full w-full max-w-lg overflow-y-auto bg-white p-5"><div className="flex items-center justify-between border-b pb-4"><h2 className="text-xl font-black text-mai-forest">Pesanan saya</h2><button onClick={() => setOrdersOpen(false)}><X/></button></div>{orders.map(order => <article key={order.order_number} className="border-b py-4"><div className="flex justify-between gap-3"><p className="font-bold">{order.order_number}</p><span className="text-xs font-bold uppercase text-mai-green">{order.status}</span></div><p className="mt-1 text-sm text-slate-500">{order.payment_status} · {order.payment_method.replace('_', ' ')} · {money(order.total_amount_idr)}</p>{(order.discount_amount_idr || 0) > 0 && <p className="mt-1 text-xs font-semibold text-emerald-700">Voucher: hemat {money(order.discount_amount_idr || 0)} dari {money(order.subtotal_amount_idr || 0)}</p>}{manualTransferFallbacks.includes(order.order_number) && order.payment_method === 'bank_transfer' && order.payment_status === 'unpaid' && <BankTransferConfirmation orderNumber={order.order_number} amount={order.total_amount_idr} request={request} notify={setNotice} />}<p className="mt-2 text-xs text-slate-500">{order.items.map(i => `${i.product_name} × ${i.quantity}`).join(', ')}</p>{order.shipments?.length > 0 && <div className="mt-3 space-y-2 rounded-xl bg-slate-50 p-3">{order.shipments.map(shipment => <div key={shipment.store_id} className="text-xs"><p className="font-bold text-mai-forest">Toko #{shipment.store_id} · {shipment.status}</p>{shipment.courier_name ? <p className="mt-1 text-slate-600">Kurir: {shipment.courier_name} · Resi: {shipment.tracking_number}</p> : <p className="mt-1 text-slate-400">Informasi resi belum tersedia.</p>}{shipment.shipped_at && <p className="text-slate-400">Dikirim: {new Date(shipment.shipped_at).toLocaleString('id-ID')}</p>}</div>)}</div>}<div className="mt-3 flex flex-wrap gap-2">{order.payment_method !== 'cod' && order.status === 'pending' && order.payment_status === 'unpaid' && <button onClick={() => void payOrder(order.order_number)} disabled={busy} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white disabled:opacity-50">Lanjutkan pembayaran</button>}<button onClick={() => void loadOrderHistory(order.order_number)} disabled={historyLoading === order.order_number} className="rounded-full border border-mai-forest px-3 py-2 text-xs font-bold text-mai-forest disabled:opacity-50">{historyLoading === order.order_number ? 'Memuat...' : 'Riwayat status'}</button>{order.status === 'pending' && order.payment_status === 'unpaid' && <button onClick={() => void cancelOrder(order.order_number)} disabled={busy} className="rounded-full border border-red-200 px-3 py-2 text-xs font-bold text-red-600 disabled:opacity-50">Batalkan pesanan</button>}{['shipped','completed','refunded'].includes(order.status) && <button onClick={async () => { const kind = window.prompt('Ketik RETURN untuk retur barang atau DISPUTE untuk sengketa:'); if (!kind || !['RETURN','DISPUTE'].includes(kind.trim().toUpperCase())) return; const reason = window.prompt('Jelaskan masalah (minimal 10 karakter):'); if (!reason || reason.trim().length < 10) return; const evidence_url = window.prompt('Tautan foto/video bukti (opsional):') || ''; setBusy(true); try { await request(`/orders/${order.order_number}/cases`, { method: 'POST', body: JSON.stringify({ case_type: kind.trim().toUpperCase() === 'RETURN' ? 'return' : 'dispute', reason: reason.trim(), ...(evidence_url.trim() ? { evidence_url: evidence_url.trim() } : {}) }) }); setNotice('Kasus retur/sengketa dikirim ke admin untuk ditinjau.'); } catch (error) { setNotice(error instanceof Error ? error.message : 'Pengajuan kasus gagal'); } finally { setBusy(false); } }} disabled={busy} className="rounded-full border border-blue-200 px-3 py-2 text-xs font-bold text-blue-700 disabled:opacity-50">Ajukan retur / komplain</button>}{order.payment_status === 'paid' && !['cancelled','refunded'].includes(order.status) && <button onClick={async () => { const reason = window.prompt('Jelaskan alasan pengajuan refund (minimal 10 karakter):'); if (!reason || reason.trim().length < 10) return; setBusy(true); try { await request(`/orders/${order.order_number}/refund-requests`, { method: 'POST', body: JSON.stringify({ reason: reason.trim() }) }); setNotice('Pengajuan refund berhasil dikirim untuk ditinjau admin.'); } catch (error) { setNotice(error instanceof Error ? error.message : 'Pengajuan refund gagal'); } finally { setBusy(false); } }} disabled={busy} className="rounded-full border border-amber-300 px-3 py-2 text-xs font-bold text-amber-700 disabled:opacity-50">Ajukan refund</button>}{order.status === 'shipped' && order.shipments?.length > 0 && order.shipments.every(shipment => ['shipped', 'completed', 'cancelled'].includes(shipment.status)) && <button onClick={() => void confirmDelivery(order.order_number)} disabled={busy} className="rounded-full bg-mai-forest px-3 py-2 text-xs font-bold text-white disabled:opacity-50">Konfirmasi barang diterima</button>}</div>{orderHistory[order.order_number] && <ol className="mt-3 space-y-2 border-l-2 border-mai-green pl-3">{orderHistory[order.order_number].map((entry, index) => <li key={entry.created_at + index} className="text-xs"><p className="font-bold text-mai-forest">{entry.to_status}</p><p className="text-slate-500">{entry.note} · {new Date(entry.created_at).toLocaleString('id-ID')}</p></li>)}</ol>}</article>)}{!orders.length && <p className="py-10 text-center text-sm text-slate-500">Belum ada pesanan.</p>}</div></div>}

      {sellerOpen && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"><div className="w-full max-w-md rounded-3xl bg-white p-6"><div className="mb-5 flex items-center justify-between"><h2 className="text-xl font-black text-mai-forest">Pengajuan seller</h2><button onClick={() => setSellerOpen(false)}><X/></button></div><form onSubmit={e => void applySeller(e)} className="space-y-3"><input required minLength={2} value={sellerForm.business_name} onChange={e => setSellerForm({...sellerForm,business_name:e.target.value,store_name:e.target.value})} placeholder="Nama usaha sesuai legalitas" className="w-full rounded-xl border px-4 py-3 text-sm"/><input required value={sellerForm.product_categories} onChange={e => setSellerForm({...sellerForm,product_categories:e.target.value})} placeholder="Produk yang dijual (contoh: Fashion, Makanan)" className="w-full rounded-xl border px-4 py-3 text-sm"/><input required minLength={8} value={sellerForm.contact_phone} onChange={e => setSellerForm({...sellerForm,contact_phone:e.target.value})} placeholder="Nomor WhatsApp" className="w-full rounded-xl border px-4 py-3 text-sm"/><input required inputMode="numeric" pattern="[0-9]{13}" maxLength={13} value={sellerForm.nib_number} onChange={e => setSellerForm({...sellerForm,nib_number:e.target.value.replace(/\D/g,'').slice(0,13)})} placeholder="NIB (13 digit)" className="w-full rounded-xl border px-4 py-3 text-sm"/><select value={sellerForm.business_entity_type} onChange={e => setSellerForm({...sellerForm,business_entity_type:e.target.value})} className="w-full rounded-xl border px-4 py-3 text-sm"><option value="perorangan">Usaha perorangan</option><option value="pt">PT</option><option value="cv">CV</option><option value="koperasi">Koperasi</option><option value="lainnya">Bentuk usaha lainnya</option></select><input required minLength={5} maxLength={10} pattern="[0-9]{5,10}" value={sellerForm.kbli_code} onChange={e => setSellerForm({...sellerForm,kbli_code:e.target.value.replace(/\D/g,'').slice(0,10)})} placeholder="Kode KBLI (5–10 digit)" className="w-full rounded-xl border px-4 py-3 text-sm"/><textarea required minLength={10} value={sellerForm.business_address} onChange={e => setSellerForm({...sellerForm,business_address:e.target.value})} placeholder="Alamat kegiatan usaha" className="w-full rounded-xl border px-4 py-3 text-sm"/><textarea value={sellerForm.description} onChange={e => setSellerForm({...sellerForm,description:e.target.value})} placeholder="Deskripsi usaha (opsional)" className="w-full rounded-xl border px-4 py-3 text-sm"/><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.mall_opt_in} onChange={e => setSellerForm({...sellerForm,mall_opt_in:e.target.checked})}/> Minat program RAMEIN Mall / toko pilihan</label><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.homepage_ads_opt_in} onChange={e => setSellerForm({...sellerForm,homepage_ads_opt_in:e.target.checked})}/> Minat iklan produk di halaman depan</label><label className="flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.game_promotion_opt_in} onChange={e => setSellerForm({...sellerForm,game_promotion_opt_in:e.target.checked})}/> Minat promosi produk dalam game/misi</label><div className="border-t border-orange-200 pt-2"><p className="mb-2 text-xs font-bold text-slate-700">Agenda kegiatan yang diminati</p>{[['bazaar','Bazar / pameran'],['flash_sale','Flash sale / kampanye promo'],['live_shopping','Live shopping'],['seasonal_campaign','Kampanye hari besar / musiman']].map(([value,label]) => <label key={value} className="mb-1 flex gap-2 text-xs"><input type="checkbox" checked={sellerForm.event_interests.includes(value)} onChange={e => setSellerForm({...sellerForm,event_interests:e.target.checked ? [...sellerForm.event_interests,value] : sellerForm.event_interests.filter(item => item !== value)})}/>{label}</label>)}</div><p className="text-xs text-slate-500">Pilihan promosi dicatat sebagai minat. Biaya, jadwal, kurasi, dan persetujuan akan dikonfirmasi terpisah.</p><button disabled={busy} className="w-full rounded-full bg-mai-forest py-3 font-bold text-white">Kirim pengajuan & NIB</button><p className="text-xs text-slate-500">NIB dan data usaha wajib diisi. Admin akan memeriksa legalitas sebelum menyetujui seller.</p></form></div></div>}
      {academyOpen && (user ? <RameinAcademy request={request} notify={setNotice} onClose={() => setAcademyOpen(false)} role={user.role} /> : <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"><div className="max-w-sm rounded-2xl bg-white p-6 text-center"><p className="text-lg font-black text-mai-forest">Masuk untuk membuka Academy</p><p className="mt-2 text-sm text-slate-600">Gunakan akun RAMEIN agar pendaftaran kelas tersimpan.</p><div className="mt-4 flex justify-center gap-2"><button onClick={() => setAcademyOpen(false)} className="rounded-full border px-4 py-2 text-sm">Nanti</button><button onClick={() => { setAcademyOpen(false); setAuthMode('login'); setAuthOpen(true) }} className="rounded-full bg-mai-forest px-4 py-2 text-sm font-bold text-white">Masuk</button></div></div></div>)}
      <nav aria-label="Navigasi utama RAMEIN" className="fixed inset-x-0 bottom-0 z-40 border-t border-orange-100 bg-white/95 px-2 pb-[max(env(safe-area-inset-bottom),0.5rem)] pt-2 shadow-[0_-8px_30px_rgba(24,59,89,0.08)] backdrop-blur md:hidden"><div className="mx-auto grid max-w-lg grid-cols-5 gap-1"><button type="button" onClick={() => { setAccountCenterOpen(false); window.scrollTo({ top: 0, behavior: 'smooth' }); }} className="flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-bold text-mai-forest"><span className="text-xl">⌂</span>Beranda</button><button type="button" onClick={() => { setAccountCenterOpen(false); document.getElementById('kategori')?.scrollIntoView({ behavior: 'smooth' }); }} className="flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-bold text-slate-600"><span className="text-xl">⌕</span>Jelajah</button><button type="button" onClick={() => { if (!user) { setAuthMode('login'); setAuthOpen(true); setNotice('Masuk sebagai pembeli untuk mengakses Deals dan reward.'); return; } setAccountCenterOpen(true); setActivePage('account'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} className="flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-bold text-slate-600"><span className="text-xl">✦</span>Deals</button><button type="button" onClick={() => setCartOpen(true)} className="relative flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-bold text-slate-600"><span className="text-xl">▢</span>Keranjang{cart.total_quantity > 0 && <span className="absolute right-3 top-1 rounded-full bg-red-500 px-1.5 text-[9px] text-white">{cart.total_quantity}</span>}</button><button type="button" onClick={() => { if (!user) { setAuthMode('login'); setAuthOpen(true); return; } setAccountCenterOpen(value => { const next = !value; setActivePage(next ? 'account' : 'home'); return next; }); window.scrollTo({ top: 0, behavior: 'smooth' }); }} className="flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-bold text-slate-600"><span className="text-xl">♙</span>Saya</button></div></nav>
      <PwaInstallPrompt />
      {user && <button onClick={() => { setOrdersOpen(true); void request('/orders').then(setOrders).catch(e => setNotice(e.message)) }} className="fixed bottom-24 right-5 z-30 flex items-center gap-2 rounded-full bg-mai-green px-5 py-3 text-sm font-bold text-white shadow-xl"><UserRound size={17}/> Pesanan saya</button>}
    </main>
  )
}
export default App
