import { useEffect, useState } from 'react'
import { Gamepad2, RotateCw, Sparkles, Trophy } from 'lucide-react'

const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []

type Requester = (path: string, options?: RequestInit) => Promise<any>
type Game = { game_type: string; played_today: boolean }
type Leader = { rank: number; display_name: string; points: number; is_me: boolean }
type Campaign = { game_type: string; question: string; title: string }
type Props = { request: Requester; notify: (message: string) => void; onBalance: (points: number) => void }

export default function RameinGameCenter({ request, notify, onBalance }: Props) {
  const [games, setGames] = useState<Game[]>([])
  const [leaders, setLeaders] = useState<Leader[]>([])
  const [quizQuestion, setQuizQuestion] = useState('Ibu kota Provinsi Jawa Barat adalah?')
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState('')
  const refresh = async () => { try { const [data, board, campaigns] = await Promise.all([request('/games/me'), request('/games/leaderboard'), request('/games/campaigns/active')]); setGames(asArray<Game>(data?.games)); setLeaders(asArray<Leader>(board)); const quiz = asArray<Campaign>(campaigns).find(item => item.game_type === 'quiz'); if (quiz?.question) setQuizQuestion(quiz.question) } catch { /* Games remain optional if API is unavailable. */ } }
  useEffect(() => { void refresh() }, [])
  const run = async (path: string, options?: RequestInit) => {
    setBusy(true)
    try { const result = await request(path, options); onBalance(result.balance_points); notify(`Kamu mendapat ${result.points_awarded} poin · ${result.outcome}`); await refresh() }
    catch (error) { notify(error instanceof Error ? error.message : 'Permainan belum dapat dijalankan') }
    finally { setBusy(false) }
  }
  const used = (type: string) => games.find(game => game.game_type === type)?.played_today ?? false
  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-violet-200 bg-gradient-to-br from-violet-50 to-white p-4 shadow-sm">
    <div className="mb-4 flex items-center gap-2"><Gamepad2 className="text-violet-700"/><div><h3 className="font-black text-mai-forest">RAMEIN Game Center</h3><p className="text-xs text-slate-500">Main gratis setiap hari, kumpulkan poin, tukarkan dengan voucher.</p></div></div>
    <div className="grid gap-3 md:grid-cols-3">
      <article className="rounded-xl border bg-white p-4"><Sparkles className="mb-2 text-orange-500"/><h4 className="font-bold">Scratch & Win</h4><p className="my-2 text-xs text-slate-500">Gosok kartu hadiah digital dan temukan poin kejutan.</p><button disabled={busy || used('scratch')} onClick={()=>void run('/games/scratch/play',{method:'POST'})} className="w-full rounded-full bg-orange-500 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('scratch')?'Sudah dimainkan':'Gosok kartu'}</button></article>
      <article className="rounded-xl border bg-white p-4"><RotateCw className="mb-2 text-violet-600"/><h4 className="font-bold">Spin & Win</h4><p className="my-2 text-xs text-slate-500">Putar roda keberuntungan untuk kesempatan memperoleh poin.</p><button disabled={busy || used('spin')} onClick={()=>void run('/games/spin/play',{method:'POST'})} className="w-full rounded-full bg-violet-600 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('spin')?'Sudah dimainkan':'Putar roda'}</button></article>
      <article className="rounded-xl border bg-white p-4"><Trophy className="mb-2 text-emerald-600"/><h4 className="font-bold">Quiz Harian</h4><p className="my-2 text-xs text-slate-500">{quizQuestion}</p><form onSubmit={e=>{e.preventDefault();void run('/games/quiz/answer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({answer})})}} className="space-y-2"><input value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Tulis jawabanmu" className="w-full rounded-lg border px-3 py-2 text-sm" disabled={busy || used('quiz')}/><button disabled={busy || used('quiz') || !answer.trim()} className="w-full rounded-full bg-emerald-600 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('quiz')?'Sudah dijawab':'Kirim jawaban'}</button></form></article>
    </div><div className="mt-4 rounded-xl border bg-white p-3"><h4 className="mb-2 font-bold text-mai-forest">🏆 Papan Poin RAMEIN</h4>{leaders.length ? <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{leaders.map(item=><li key={item.rank} className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${item.is_me?'bg-violet-100 font-bold':'bg-slate-50'}`}><span>#{item.rank} {item.display_name}{item.is_me?' (Kamu)':''}</span><strong>{item.points.toLocaleString('id-ID')} poin</strong></li>)}</ol> : <p className="text-xs text-slate-500">Belum ada peringkat. Jadilah pemain pertama!</p>}</div><p className="mt-3 text-[11px] text-slate-500">Setiap game gratis dan maksimal satu kali per hari. Hasil dan poin ditentukan serta dicatat oleh server.</p>
  </section>
}
