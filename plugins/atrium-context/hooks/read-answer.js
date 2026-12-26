import { NOT_A_PROJECT } from './not-a-project.js'
import { runFailure } from './run-failure.js'

// The index statuses that mean the index was read: anything else is a failure.
const ANSWERED = ['ready', 'empty']

// Reads one `atrium context` run. Returns the parsed answer, or null when the
// scope it asked for names no project; throws on any other failure.
export function readAnswer(run) {
  if (run.exitCode === NOT_A_PROJECT) return null
  let answer
  try {
    answer = JSON.parse(run.stdout)
  } catch (error) {
    if (run.exitCode !== 0) throw new Error(runFailure(run))
    throw error
  }
  // The resident service is still working. A second request doubles its load.
  if (answer?.served_by === 'service_timeout' || answer?.warnings?.includes('context_service_timeout')) {
    throw Object.assign(new Error('context_service_timeout'), { retry: false })
  }
  if (run.exitCode !== 0) throw new Error(runFailure(run))
  if (!ANSWERED.includes(answer.index_status)) throw new Error('index not readable (' + answer.index_status + ')')
  return answer
}
