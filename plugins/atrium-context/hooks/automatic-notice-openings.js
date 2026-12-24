// How a background-task notice opens. The harness submits it as a prompt, but
// nobody asked it: on 2026-12-24 notices were 1 prompt in 5, and each retrieval
// cost 10 to 15 s of CPU and handed over unrelated notes.
export const AUTOMATIC_NOTICE_OPENINGS = ['<task-notification>', '[SYSTEM NOTIFICATION - NOT USER INPUT]']
