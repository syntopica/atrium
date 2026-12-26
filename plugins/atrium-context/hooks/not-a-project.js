// `atrium context --project` refuses a directory that names no project, such as
// a session opened in the home directory. It exits 2, as every other usage
// error does, so only its message tells the refusal of the scope from a failure
// that must not widen it.
export function notAProject(run) {
  return run.exitCode === 2 && /names no project/.test(run.stderr ?? '')
}
