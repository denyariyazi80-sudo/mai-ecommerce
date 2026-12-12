import { useEffect, useRef, useState } from 'react'
import { Gamepad2, RotateCw, Sparkles, Trophy } from 'lucide-react'

const asArray = <T,>(value: unknown): T[] => Array.isArray(value) ? value as T[] : value && typeof value === 'object' && 'items' in value && Array.isArray((value as { items?: unknown }).items) ? (value as { items: T[] }).items : []
type Requester = (path: string, options?: RequestInit) => Promise<any>
type Game = { game_type: string; played_today: boolean }
type Leader = { rank: number; display_name: string; points: number; is_me: boolean }
type Campaign = { game_type: string; question: string; title: string }
type Result = { points_awarded: number; outcome: string; balance_points: number }
type Props = { request: Requester; notify: (message: string) => void; onBalance: (points: number) => void }

export default function RameinGameCenter({ request, notify, onBalance }: Props) {
  const [games, setGames] = useState<Game[]>([])
  const [leaders, setLeaders] = useState<Leader[]>([])
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [missions, setMissions] = useState<any>(null)
  const [wordAnswer, setWordAnswer] = useState('')
  const [memoryAnswer, setMemoryAnswer] = useState('')
  const [quizQuestion, setQuizQuestion] = useState('Ibu kota Provinsi Jawa Barat adalah?')
  const [busy, setBusy] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [answer, setAnswer] = useState('')
  const [scratchProgress, setScratchProgress] = useState(0)
  const [scratchResult, setScratchResult] = useState<Result | null>(null)
  const [spinResult, setSpinResult] = useState<Result | null>(null)
  const [wheelRotation, setWheelRotation] = useState(0)
  const scratchPointer = useRef(false)
  const scratchMoves = useRef(0)

  const refresh = async () => {
    const errors: string[] = []
    try {
      const data = await request('/games/me')
      setGames(asArray<Game>(data?.games))
    } catch (error) {
      errors.push(error instanceof Error ? `Status permainan: ${error.message}` : 'Status permainan gagal dimuat.')
    }
    try {
      const board = await request('/games/leaderboard')
      setLeaders(asArray<Leader>(board))
    } catch {
      setLeaders([])
    }
    try {
      const active = await request('/games/campaigns/active')
      const list = asArray<Campaign>(active)
      setCampaigns(list)
      const quiz = list.find(item => item.game_type === 'quiz')
      if (quiz?.question) setQuizQuestion(quiz.question)
    } catch (error) {
      errors.push(error instanceof Error ? `Kampanye permainan: ${error.message}` : 'Kampanye permainan gagal dimuat.')
    }
    try {
      setMissions(await request('/games/missions'))
    } catch (error) {
      setMissions(null)
      errors.push(error instanceof Error ? `Misi permainan: ${error.message}` : 'Misi permainan gagal dimuat.')
    }
    setLoadError(errors.join(' '))
  }
  useEffect(() => { void refresh() }, [])

  const play = async (path: string): Promise<Result | null> => {
    setBusy(true)
    try {
      const result = await request(path, { method: 'POST', ...(path.endsWith('/answer') ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ answer: path.includes('/word/') ? wordAnswer : path.includes('/memory/') ? memoryAnswer : answer }) } : {}) }) as Result
      onBalance(result.balance_points)
      notify(`Kamu mendapat ${result.points_awarded} poin · ${result.outcome}`)
      await refresh()
      return result
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Permainan belum dapat dijalankan')
      await refresh()
      return null
    } finally { setBusy(false) }
  }

  const scratch = async () => {
    if (busy || used('scratch') || scratchResult) return
    const result = await play('/games/scratch/play')
    if (result) setScratchResult(result)
  }
  const spin = async () => {
    if (busy || used('spin') || spinResult) return
    const result = await play('/games/spin/play')
    if (result) {
      setWheelRotation(value => value + 1440 + (result.points_awarded * 17 + 31) % 360)
      setSpinResult(result)
    }
  }
  const claimMission = async (period: 'daily' | 'weekly') => {
    setBusy(true)
    try {
      const result = await request(`/games/missions/${period}/claim`, { method: 'POST' }) as { points_awarded: number; balance_points: number }
      onBalance(result.balance_points)
      notify(`Hadiah misi diklaim: +${result.points_awarded} poin`)
      await refresh()
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Hadiah misi belum dapat diklaim')
      await refresh()
    } finally { setBusy(false) }
  }
  const used = (type: string) => games.find(game => game.game_type === type)?.played_today ?? false
  const scratchMove = () => {
    if (!scratchPointer.current || scratchResult || busy || used('scratch')) return
    scratchMoves.current += 1
    setScratchProgress(Math.min(100, scratchMoves.current * 12))
    if (scratchMoves.current >= 8) { scratchPointer.current = false; void scratch() }
  }

  return <section className="mx-auto mt-4 max-w-7xl rounded-2xl border border-violet-200 bg-gradient-to-br from-violet-50 to-white p-4 shadow-sm">
    {loadError && <p role="alert" className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">{loadError} Bagian lain tetap dapat digunakan.</p>}
    <div className="mb-4 flex items-center gap-2"><Gamepad2 className="text-violet-700"/><div><h3 className="font-black text-mai-forest">RAMEIN Game Center</h3><p className="text-xs text-slate-500">Main gratis setiap hari, kumpulkan poin, tukarkan dengan voucher.</p></div></div>
    <div className="grid gap-3 md:grid-cols-3">
      <article className="rounded-xl border bg-white p-4"><Sparkles className="mb-2 text-orange-500"/><h4 className="font-bold">Scratch & Win</h4><p className="my-2 text-xs text-slate-500">Usap kartu dengan jari atau mouse sampai hadiah terbuka.</p>
        <button type="button" disabled={busy || used('scratch') || !!scratchResult} onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);scratchPointer.current=true;scratchMove()}} onPointerMove={scratchMove} onPointerUp={()=>{scratchPointer.current=false}} onPointerCancel={()=>{scratchPointer.current=false}} className="relative flex min-h-32 w-full touch-none select-none flex-col items-center justify-center overflow-hidden rounded-xl border-2 border-dashed border-orange-300 bg-gradient-to-br from-orange-100 to-amber-200 p-3 text-center disabled:opacity-70">
          {scratchResult ? <><strong className="text-2xl text-orange-700">{scratchResult.points_awarded} POIN</strong><span className="text-xs">{scratchResult.outcome}</span></> : used('scratch') ? <strong className="text-sm text-slate-500">Sudah dimainkan hari ini</strong> : <><Sparkles className="mb-1 text-orange-600"/><strong className="text-sm text-orange-800">GOSOK DI SINI</strong><span className="text-[11px] text-orange-700">Usap 8 kali untuk membuka hadiah</span><span className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/70"><span className="block h-full rounded-full bg-orange-500 transition-all" style={{width:`${scratchProgress}%`}}/></span></>}
        </button>
      </article>
      <article className="rounded-xl border bg-white p-4"><RotateCw className="mb-2 text-violet-600"/><h4 className="font-bold">Spin & Win</h4><p className="my-2 text-xs text-slate-500">Putar roda hadiah dan lihat hasil undian dari server.</p>
        <div className="mx-auto my-3 flex h-36 w-36 items-center justify-center">
          <div className="relative flex h-32 w-32 items-center justify-center rounded-full border-4 border-violet-300 bg-[conic-gradient(#8b5cf6_0_25%,#f59e0b_25%_50%,#10b981_50%_75%,#ec4899_75%_100%)] shadow-lg transition-transform duration-[3500ms] ease-out" style={{transform:`rotate(${wheelRotation}deg)`}}>
            <div className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-white bg-white text-xs font-black text-violet-800 shadow">MAI</div>
            <span className="absolute -top-3 left-1/2 -translate-x-1/2 text-xl">▼</span>
          </div>
        </div>
        {spinResult && <p className="mb-2 text-center text-sm font-bold text-violet-700">{spinResult.points_awarded} poin · {spinResult.outcome}</p>}
        <button disabled={busy || used('spin') || !!spinResult} onClick={()=>void spin()} className="w-full rounded-full bg-violet-600 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('spin')?'Sudah dimainkan':spinResult?'Hasil sudah keluar':busy?'Memutar...':'PUTAR RODA'}</button>
      </article>
      <article className="rounded-xl border bg-white p-4"><Trophy className="mb-2 text-emerald-600"/><h4 className="font-bold">Quiz Harian</h4><p className="my-2 text-xs text-slate-500">{quizQuestion}</p><form onSubmit={e=>{e.preventDefault();if(!busy&&!used('quiz'))void play('/games/quiz/answer')}} className="space-y-2"><input value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Tulis jawabanmu" className="w-full rounded-lg border px-3 py-2 text-sm" disabled={busy || used('quiz')}/><button disabled={busy || used('quiz') || !answer.trim()} className="w-full rounded-full bg-emerald-600 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('quiz')?'Sudah dijawab':'Kirim jawaban'}</button></form></article>
    </div>

    <div className="mt-4 grid gap-3 md:grid-cols-2">
      <article className="rounded-xl border border-sky-200 bg-white p-4">
        <h4 className="font-bold text-sky-800">🧩 Cocokkan Kartu</h4>
        <p className="my-2 text-xs text-slate-600">{campaigns.find(item => item.game_type === 'memory')?.question || 'Tantangan pasangan kartu belum dijadwalkan admin.'}</p>
        <input value={memoryAnswer} onChange={e=>setMemoryAnswer(e.target.value)} placeholder="Masukkan pasangan kartu" className="w-full rounded-lg border px-3 py-2 text-sm" disabled={busy || used('memory')}/>
        <button type="button" disabled={busy || used('memory') || !memoryAnswer.trim() || !campaigns.some(item=>item.game_type==='memory')} onClick={()=>void play('/games/memory/answer')} className="mt-2 w-full rounded-full bg-sky-600 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('memory')?'Sudah dimainkan hari ini':'Periksa pasangan'}</button>
      </article>
      <article className="rounded-xl border border-amber-200 bg-white p-4">
        <h4 className="font-bold text-amber-800">🔤 Tebak Kata</h4>
        <p className="my-2 text-xs text-slate-600">{campaigns.find(item => item.game_type === 'word')?.question || 'Tantangan kata belum dijadwalkan admin.'}</p>
        <input value={wordAnswer} onChange={e=>setWordAnswer(e.target.value)} placeholder="Tulis kata jawaban" className="w-full rounded-lg border px-3 py-2 text-sm" disabled={busy || used('word')}/>
        <button type="button" disabled={busy || used('word') || !wordAnswer.trim() || !campaigns.some(item=>item.game_type==='word')} onClick={()=>void play('/games/word/answer')} className="mt-2 w-full rounded-full bg-amber-500 px-3 py-2 text-sm font-bold text-white disabled:bg-slate-300">{used('word')?'Sudah dimainkan hari ini':'Tebak kata'}</button>
      </article>
    </div>
    {missions && <div className="mt-4 grid gap-3 sm:grid-cols-2">
      {(['daily','weekly'] as const).map(key => {
        const mission = missions[key]
        return <article key={key} className="rounded-xl border bg-white p-3">
          <div className="flex items-center justify-between"><strong className="text-sm">{key==='daily'?'🎯 Misi Harian':'🏅 Misi Mingguan'}</strong><span className="text-xs font-bold text-violet-700">{mission.progress}/{mission.target}</span></div>
          <p className="my-1 text-xs text-slate-600">{mission.description}</p>
          <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-500" style={{width:`${mission.progress/mission.target*100}%`}}/></div>
          <p className="mt-1 text-[11px] text-slate-500">{mission.claimed?'Hadiah sudah diklaim':mission.completed?'Target tercapai · hadiah '+mission.reward_points+' poin':'Hadiah misi: '+mission.reward_points+' poin'}</p>
          <button type="button" disabled={busy || !mission.completed || mission.claimed} onClick={()=>void claimMission(key)} className="mt-2 w-full rounded-full bg-violet-600 px-3 py-1.5 text-xs font-bold text-white disabled:bg-slate-300">{mission.claimed?'Sudah diklaim':mission.completed?'Klaim hadiah':'Selesaikan misi untuk klaim'}</button>
        </article>
      })}
    </div>}
    <div className="mt-4 rounded-xl border bg-white p-3"><h4 className="mb-2 font-bold text-mai-forest">🏆 Papan Poin RAMEIN</h4>{leaders.length ? <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{leaders.map(item=><li key={item.rank} className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${item.is_me?'bg-violet-100 font-bold':'bg-slate-50'}`}><span>#{item.rank} {item.display_name}{item.is_me?' (Kamu)':''}</span><strong>{item.points.toLocaleString('id-ID')} poin</strong></li>)}</ol> : <p className="text-xs text-slate-500">Belum ada peringkat. Jadilah pemain pertama!</p>}</div>
    <p className="mt-3 text-[11px] text-slate-500">Setiap game gratis dan maksimal satu kali per hari. Hasil hadiah ditentukan server dan poin dicatat ke ledger akun.</p>
  </section>
}
