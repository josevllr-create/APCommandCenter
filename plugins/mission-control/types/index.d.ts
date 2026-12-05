export type Vitals = {
  load: string
  memUsedMb: number
  memTotalMb: number
  diskUsed: string
  diskPct: number
  uptime: string
  branch: string
  dirty: number
  ahead: string
  lastCommit: string
  at: number
}
export type Activity = {
  startedAt: number
  prompts: number
  tools: Record<string, number>
  running: string[]
  recent: string[]
}

declare module 'claude-code' {
  interface PluginState {
    'mission-control': { vitals: Shaped<Vitals | null>; activity: Shaped<Activity> }
  }
}
