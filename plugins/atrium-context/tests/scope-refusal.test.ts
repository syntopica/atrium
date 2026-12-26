import { expect, test } from 'claude-code/testing'

const PROMPT = 'how is the prompt hook registered in this project'
const ANSWER = { index_status: 'ready', evidence: [] }

// The engine beneath the mod: `atrium` answers the scoped run with `first` and
// any later run with a healthy, empty index.
function stubs(on, first, seen) {
  seen.argvs = []
  on('clock.sleep', () => ({ value: undefined }))
  on('clock.every', () => ({ deny: 'no timers in this test' }))
  on('clock.after', () => ({ deny: 'no timers in this test' }))
  on('clock.now', () => ({ value: 0 }))
  on('session.cwd', () => ({ value: '/work/repo' }))
  on('process.run', ($, e) => {
    seen.argvs.push(e.argv)
    return { value: seen.argvs.length === 1 ? first : { exitCode: 0, stdout: JSON.stringify(ANSWER), stderr: '' } }
  })
  on('ui.status', () => ({ value: undefined }))
  on('ui.log', () => ({ value: undefined }))
  on('prompt.submit', ($, e) => ({ text: e.text }))
}

test('never widens the scope on an exit 2 that does not refuse the project', async ($, on) => {
  const seen: any = {}
  const stderr = 'usage: atrium\natrium: error: query must be a non-empty string'
  stubs(on, { exitCode: 2, stdout: '', stderr }, seen)
  await $.prompt.submit({ text: PROMPT })
  expect(seen.argvs.every((argv) => argv.includes('--project'))).toBe(true)
})

test('asks again without a scope when the directory names no project', async ($, on) => {
  const seen: any = {}
  const stderr = "usage: atrium\natrium: error: '/work/repo' is in no repository, so it names no project"
  stubs(on, { exitCode: 2, stdout: '', stderr }, seen)
  await $.prompt.submit({ text: PROMPT })
  expect(seen.argvs.length).toBe(2)
  expect(seen.argvs[1].includes('--project')).toBe(false)
})
