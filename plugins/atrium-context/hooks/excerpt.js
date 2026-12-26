const EXCERPT_CHARACTERS = 220

// Server offsets count Unicode code points before whitespace is collapsed.
export function excerpt(text, focus = 0) {
  const flat = Array.from(text.split(/\s+/).filter(Boolean).join(' '))
  if (flat.length <= EXCERPT_CHARACTERS) return flat.join('')
  const prefix = Array.from(text).slice(0, focus).join('')
  const middle = Array.from(prefix.split(/\s+/).filter(Boolean).join(' ')).length
  const start = Math.max(0, Math.min(middle - EXCERPT_CHARACTERS / 2, flat.length - EXCERPT_CHARACTERS))
  const end = start + EXCERPT_CHARACTERS
  return (start ? '...' : '') + flat.slice(start, end).join('').trim() + (end < flat.length ? '...' : '')
}
