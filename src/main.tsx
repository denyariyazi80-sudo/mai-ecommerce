import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

class RameinErrorBoundary extends React.Component<
  React.PropsWithChildren,
  { error: Error | null }
> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.error('RAMEIN render error:', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <main style={{ minHeight: '100vh', padding: '48px 24px', background: '#fff8ed', color: '#183b59', fontFamily: 'Arial, sans-serif' }}>
          <section style={{ maxWidth: 760, margin: '0 auto', padding: 28, background: '#fff', borderRadius: 20, border: '1px solid #f1d8c5' }}>
            <h1 style={{ margin: '0 0 12px', fontSize: 28, fontWeight: 800 }}>RAMEIN sedang mengalami kendala tampilan</h1>
            <p style={{ marginBottom: 16 }}>Pesan error agar perbaikan bisa dilakukan:</p>
            <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', padding: 16, borderRadius: 12, background: '#fff1e8', color: '#9b2c1f' }}>{this.state.error.message}</pre>
            <button onClick={() => window.location.reload()} style={{ marginTop: 12, padding: '12px 20px', border: 0, borderRadius: 999, background: '#183b59', color: '#fff', fontWeight: 700, cursor: 'pointer' }}>Muat ulang RAMEIN</button>
          </section>
        </main>
      )
    }
    return this.props.children
  }
}

if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    void navigator.serviceWorker.register('/sw.js').catch((error) => {
      console.error('RAMEIN service worker registration failed:', error)
    })
  })
}

const rootElement = document.getElementById('root')
if (!rootElement) throw new Error('Elemen #root tidak ditemukan di index.html')

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <RameinErrorBoundary>
      <App />
    </RameinErrorBoundary>
  </React.StrictMode>,
)
