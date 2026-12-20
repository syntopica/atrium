import { shouldSkip } from './should-skip.js'

// A subagent that needs no retrieval of its own: a fork inherits the whole
// conversation, evidence included, and a short task is an aside.
export function subagentSkip(spawn) {
  return spawn.fork || spawn.subagentType === 'fork' || shouldSkip(spawn.prompt ?? '')
}
