import { AUTOMATIC_NOTICE_OPENINGS } from './automatic-notice-openings.js'

const MIN_PROMPT_CHARACTERS = 24

// Skip what retrieval cannot help: slash commands, shell escapes, asides,
// automatic notices.
export function shouldSkip(prompt) {
  const stripped = prompt.trim()
  if (AUTOMATIC_NOTICE_OPENINGS.some((opening) => stripped.startsWith(opening))) return true
  return stripped.length < MIN_PROMPT_CHARACTERS || ['/', '!', '#'].includes(stripped[0])
}
