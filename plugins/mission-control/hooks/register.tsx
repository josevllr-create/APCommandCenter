import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'
type Dollar = EngineInterface

import type { Activity, Vitals } from '../types'

const PANE = 'mission-control'
const vitals = atom({ plugin: 'mission-control', key: 'vitals' } as const, null, { shape: 'vitals-1' })
const activity = atom(
  { plugin: 'mission-control', key: 'activity' } as const,
  { startedAt: 0, prompts: 0, tools: {}, running: [], recent: [] } as Activity,
  { shape: 'activity-1' },
)

const PROBE = [
  'cut -d" " -f1-3 /proc/loadavg',
  "awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}END{print int((t-a)/1024), int(t/1024)}' /proc/meminfo",
  "df -h --output=used,pcent \"$PWD\" | tail -1",
  "awk '{s=int($1);printf \"%dh %dm\", s/3600, (s%3600)/60}' /proc/uptime; echo",
  'git rev-parse --abbrev-ref HEAD 2>/dev/null || echo -',
  'git status --porcelain 2>/dev/null | wc -l',
  "git rev-list --left-right --count @{u}...HEAD 2>/dev/null | awk '{print \"↓\"$1\" ↑\"$2} END{if(NR==0)print \"no upstream\"}'",
  "git log -1 --format='%h %s' 2>/dev/null | cut -c1-48 || echo -",
].join('; ')

let ticking = false

const bar = (pct: number, width = 16) => {
  const n = Math.max(0, Math.min(width, Math.round((pct / 100) * width)))
  return '█'.repeat(n) + '░'.repeat(width - n)
}
const tone = (pct: number) => (pct > 85 ? 'red' : pct > 60 ? 'yellow' : 'green')
const since = (ms: number) => {
  const s = Math.max(0, Math.floor(ms / 1000))
  return `${Math.floor(s / 3600)}h ${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}m ${String(s % 60).padStart(2, '0')}s`
}

async function refresh($: Dollar) {
  try {
    const { stdout } = await $.process.run(['sh', '-c', PROBE], { timeoutMs: 8000 })
    const l = stdout.split('\n')
    const [used, total] = (l[1] ?? '0 0').split(' ').map(Number)
    const [diskUsed = '?', pct = '0%'] = (l[2] ?? '').trim().split(/\s+/)
    const v: Vitals = {
      load: l[0] ?? '?',
      memUsedMb: used || 0,
      memTotalMb: total || 1,
      diskUsed,
      diskPct: parseInt(pct, 10) || 0,
      uptime: l[3] ?? '?',
      branch: l[4] ?? '-',
      dirty: parseInt(l[5] ?? '0', 10) || 0,
      ahead: l[6] ?? '',
      lastCommit: l[7] ?? '',
      at: await $.clock.now(),
    }
    await update($, vitals, () => v)
  } catch {
    /* probe failed; keep the last reading */
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.command.register({ name: 'mission-control', description: 'Open the Mission Control dashboard pane' })
    const now = await $.clock.now()
    await update($, activity, a => (a.startedAt ? a : { ...a, startedAt: now }))
    void $.ui.open({ id: PANE, title: '🛰  Mission Control' })
    if (!ticking) {
      ticking = true
      void refresh($)
      $.clock.every(5000, () => void refresh($))
    }
    return started
  })

  on('command.run', { command: 'mission-control' }, async $ => {
    await $.ui.open({ id: PANE, title: '🛰  Mission Control' })
    return { text: 'Mission Control opened.' }
  })

  on('prompt.submit', async ($, e, next) => {
    await update($, activity, a => ({ ...a, prompts: a.prompts + 1 })).catch(() => {})
    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const name = String(e.tool)
    await update($, activity, a => ({
      ...a,
      tools: { ...a.tools, [name]: (a.tools[name] ?? 0) + 1 },
      running: [...a.running, name],
      recent: [name, ...a.recent].slice(0, 6),
    })).catch(() => {})
    try {
      return await next(e)
    } finally {
      await update($, activity, a => {
        const i = a.running.indexOf(name)
        return { ...a, running: i < 0 ? a.running : [...a.running.slice(0, i), ...a.running.slice(i + 1)] }
      }).catch(() => {})
    }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const v = await read($, vitals)
    const a = await read($, activity)
    const now = await $.clock.now()
    const memPct = v ? Math.round((v.memUsedMb / v.memTotalMb) * 100) : 0
    const top = Object.entries(a.tools).sort((x, y) => y[1] - x[1]).slice(0, 6)
    const max = top[0]?.[1] ?? 1
    const total = Object.values(a.tools).reduce((s, n) => s + n, 0)

    return (
      <Box flexDirection="column" gap={1}>
        <Box flexDirection="column">
          <Text bold color="cyan">◆ CONTAINER</Text>
          {!v && <Text dimColor>Probing…</Text>}
          {v && (
            <Box flexDirection="column">
              <Text>
                MEM  <Text color={tone(memPct)}>{bar(memPct)}</Text> {memPct}% · {(v.memUsedMb / 1024).toFixed(1)}/{(v.memTotalMb / 1024).toFixed(1)} GB
              </Text>
              <Text>
                DISK <Text color={tone(v.diskPct)}>{bar(v.diskPct)}</Text> {v.diskPct}% · {v.diskUsed}
              </Text>
              <Text>LOAD {v.load}   UP {v.uptime}</Text>
              <Text dimColor>updated {Math.round((now - v.at) / 1000)}s ago · every 5s</Text>
            </Box>
          )}
        </Box>

        <Box flexDirection="column">
          <Text bold color="magenta">◆ REPO</Text>
          {v && (
            <Box flexDirection="column">
              <Text>
                ⎇ <Text bold>{v.branch}</Text>  <Text dimColor>{v.ahead}</Text>
              </Text>
              <Text color={v.dirty ? 'yellow' : 'green'}>
                {v.dirty ? `● ${v.dirty} uncommitted change${v.dirty === 1 ? '' : 's'}` : '✓ working tree clean'}
              </Text>
              <Text dimColor>{v.lastCommit}</Text>
            </Box>
          )}
        </Box>

        <Box flexDirection="column">
          <Text bold color="green">◆ SESSION</Text>
          <Text>
            ⏱ {a.startedAt ? since(now - a.startedAt) : '–'}   💬 {a.prompts} prompts   🔧 {total} tool calls
          </Text>
          {a.running.length > 0 && <Text color="yellow">▶ running: {a.running.join(', ')}</Text>}
          {top.map(([tool, n]) => (
            <Text>
              <Text color="blue">{bar((n / max) * 100, 12)}</Text> {String(n).padStart(3)} {tool.replace(/^mcp__/, '')}
            </Text>
          ))}
          {top.length === 0 && <Text dimColor>No tool calls yet.</Text>}
          {a.recent.length > 0 && <Text dimColor>recent: {a.recent.join(' → ')}</Text>}
        </Box>
      </Box>
    )
  })
}
