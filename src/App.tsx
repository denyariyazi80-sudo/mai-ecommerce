import { ArrowRight, Heart, Search, ShoppingBag, Store, Truck } from 'lucide-react'

const categories = ['Fashion', 'Elektronik', 'Kecantikan', 'Rumah Tangga', 'Makanan', 'Aksesoris']

const products = [
  { name: 'Koleksi Fashion Pilihan', category: 'Fashion', price: 'Mulai Rp89.000', tag: 'Pilihan MAI', tone: 'from-rose-100 to-orange-50', mark: '✦' },
  { name: 'Perlengkapan Harian', category: 'Rumah Tangga', price: 'Mulai Rp35.000', tag: 'Favorit', tone: 'from-amber-100 to-yellow-50', mark: '⌂' },
  { name: 'Aksesoris Gaya', category: 'Aksesoris', price: 'Mulai Rp49.000', tag: 'Tren', tone: 'from-sky-100 to-indigo-50', mark: '◇' },
  { name: 'Beauty Essentials', category: 'Kecantikan', price: 'Mulai Rp59.000', tag: 'Terbaru', tone: 'from-pink-100 to-fuchsia-50', mark: '✿' },
]

function App() {
  return (
    <main className="min-h-screen bg-mai-cream text-slate-900">
      <div className="bg-mai-forest px-4 py-2 text-center text-xs font-medium tracking-wide text-white sm:text-sm">
        Selamat datang di MAI E-Commerce · Temukan produk pilihan Indonesia
      </div>

      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <a href="#" className="shrink-0 text-xl font-black tracking-tight text-mai-forest sm:text-2xl">
            MAI<span className="text-mai-green">.</span>
            <span className="ml-1 text-xs font-semibold tracking-normal text-slate-500">marketplace</span>
          </a>
          <div className="hidden flex-1 items-center rounded-full border border-slate-200 bg-slate-50 px-4 py-2.5 md:flex">
            <Search size={18} className="text-slate-400" />
            <span className="ml-3 text-sm text-slate-400">Cari produk, brand, atau toko...</span>
          </div>
          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            <button className="hidden rounded-full px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 sm:block">Masuk</button>
            <button className="rounded-full bg-mai-forest px-4 py-2.5 text-sm font-semibold text-white hover:bg-mai-green">Daftar</button>
            <button aria-label="Keranjang belanja" className="relative rounded-full border border-slate-200 p-2.5 text-mai-forest">
              <ShoppingBag size={19} />
              <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-mai-lime" />
            </button>
          </div>
        </div>
      </header>

      <section className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-[1.1fr_0.9fr] md:items-center md:py-16 lg:px-8">
        <div>
          <span className="inline-flex rounded-full bg-lime-100 px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-mai-forest">Belanja · Temukan · Dukung Lokal</span>
          <h1 className="mt-5 max-w-2xl text-4xl font-black leading-tight tracking-tight text-mai-forest sm:text-5xl lg:text-6xl">
            Temukan yang kamu suka. <span className="text-mai-green">Dukung usaha lokal.</span>
          </h1>
          <p className="mt-5 max-w-xl text-base leading-7 text-slate-600 sm:text-lg">
            Jelajahi produk pilihan dari berbagai penjual Indonesia dalam satu tempat. Pengalaman belanja yang lebih dekat, mudah, dan menyenangkan.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href="#produk" className="inline-flex items-center gap-2 rounded-full bg-mai-forest px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-mai-forest/10 hover:bg-mai-green">
              Mulai belanja <ArrowRight size={17} />
            </a>
            <a href="#seller" className="inline-flex items-center gap-2 rounded-full border border-slate-300 bg-white px-6 py-3.5 text-sm font-bold text-mai-forest hover:border-mai-green">
              <Store size={17} /> Mulai berjualan
            </a>
          </div>
          <div className="mt-9 flex flex-wrap gap-x-6 gap-y-3 text-xs font-medium text-slate-500">
            <span className="inline-flex items-center gap-2"><Truck size={16} /> Pilihan pengiriman</span>
            <span className="inline-flex items-center gap-2"><Heart size={16} /> Dukung seller lokal</span>
          </div>
        </div>

        <div className="relative min-h-72 overflow-hidden rounded-[2rem] bg-gradient-to-br from-mai-forest via-mai-green to-emerald-700 p-7 text-white sm:min-h-96 sm:p-10">
          <div className="absolute -right-16 -top-16 h-64 w-64 rounded-full border-[35px] border-white/10" />
          <div className="absolute -bottom-20 -left-10 h-64 w-64 rounded-full bg-mai-lime/15 blur-2xl" />
          <div className="relative flex h-full min-h-60 flex-col justify-between sm:min-h-80">
            <div className="text-sm font-semibold text-lime-100">EKOSISTEM BELANJA BARU</div>
            <div>
              <div className="mb-4 text-6xl sm:text-7xl">✳</div>
              <p className="max-w-sm text-3xl font-black leading-tight sm:text-4xl">Satu tempat, banyak kemungkinan.</p>
              <p className="mt-3 max-w-sm text-sm leading-6 text-white/75">Belanja dari beragam toko dan temukan produk yang sesuai kebutuhanmu.</p>
            </div>
            <div className="mt-6 flex items-center justify-between border-t border-white/20 pt-4 text-xs font-semibold text-white/80">
              <span>MAI E-COMMERCE</span><span>INOVASI · KOLABORASI · TRANSFORMASI</span>
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-slate-200 bg-white py-6">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-bold text-mai-forest">Jelajahi kategori</h2><span className="text-xs text-slate-400">Pilihan untukmu</span></div>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {categories.map((category) => <button key={category} className="shrink-0 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:border-mai-green hover:bg-lime-50 hover:text-mai-forest">{category}</button>)}
          </div>
        </div>
      </section>

      <section id="produk" className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
        <div className="mb-7 flex items-end justify-between gap-4">
          <div><p className="text-xs font-bold uppercase tracking-widest text-mai-green">Kurasi marketplace</p><h2 className="mt-2 text-2xl font-black text-mai-forest sm:text-3xl">Temukan produk pilihan</h2><p className="mt-2 text-sm text-slate-500">Contoh tampilan katalog — produk akan terhubung ke data seller.</p></div>
          <a href="#" className="hidden items-center gap-1 text-sm font-bold text-mai-green sm:inline-flex">Lihat semua <ArrowRight size={16} /></a>
        </div>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4 md:gap-5">
          {products.map((product) => (
            <article key={product.name} className="overflow-hidden rounded-2xl border border-slate-200 bg-white transition hover:-translate-y-1 hover:shadow-lg">
              <div className={`relative flex aspect-[4/3] items-center justify-center bg-gradient-to-br ${product.tone}`}>
                <span className="text-6xl font-light text-slate-700/50">{product.mark}</span>
                <span className="absolute left-3 top-3 rounded-full bg-white/90 px-2.5 py-1 text-[10px] font-bold text-mai-forest">{product.tag}</span>
                <button aria-label={`Simpan ${product.name}`} className="absolute right-3 top-3 rounded-full bg-white/90 p-2 text-slate-500 hover:text-rose-500"><Heart size={15} /></button>
              </div>
              <div className="p-3 sm:p-4"><p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">{product.category}</p><h3 className="mt-1 line-clamp-2 min-h-10 text-sm font-bold text-slate-800">{product.name}</h3><p className="mt-2 text-sm font-extrabold text-mai-green">{product.price}</p></div>
            </article>
          ))}
        </div>
      </section>

      <section id="seller" className="bg-lime-100/70">
        <div className="mx-auto flex max-w-7xl flex-col gap-5 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <div><p className="text-xs font-bold uppercase tracking-widest text-mai-green">Untuk pelaku usaha</p><h2 className="mt-2 text-2xl font-black text-mai-forest">Punya produk? Tumbuh bersama MAI.</h2><p className="mt-2 max-w-xl text-sm leading-6 text-slate-600">Bangun toko digital dan jangkau lebih banyak calon pelanggan melalui marketplace MAI.</p></div>
          <a href="mailto:hello@maisolutionhub.com" className="inline-flex shrink-0 items-center justify-center gap-2 rounded-full bg-mai-forest px-6 py-3.5 text-sm font-bold text-white hover:bg-mai-green">Daftar sebagai seller <ArrowRight size={17} /></a>
        </div>
      </section>

      <footer className="bg-mai-forest px-4 py-8 text-white sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div><p className="text-lg font-black">MAI<span className="text-mai-lime">.</span> E-Commerce</p><p className="mt-1 text-xs text-white/60">Marketplace Indonesia oleh MAI Solution Hub</p></div>
          <p className="text-xs text-white/50">© {new Date().getFullYear()} MAI Solution Hub. All rights reserved.</p>
        </div>
      </footer>
    </main>
  )
}

export default App
