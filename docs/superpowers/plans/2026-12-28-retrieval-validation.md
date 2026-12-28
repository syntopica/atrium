# Retrieval validation after the December audit

Work on main from 1141c59. Scribe stays at 0df2224. No service changes, archive reads, new captures or private exports. The previous pilot is diagnostic only. The external plan check succeeded after correcting the selected profile. Its recommendations informed rank cutoffs, paired intervals, slices and fixed-score comparisons. The author, two blind reviewers and code reviewers worked separately.

- [x] Freeze new bilingual questions, answer inventory and document plus Git history excerpts from two real projects before ranking. Check historical exclusions if available. A missing split prevents certification.
- [x] Pair unscoped hybrid, dense, lexical and local vendor retrieval on identical text. Use eight slots, 16,000 characters, shared vectors and no generation. Blind the pooled passages. Separate multi-source completeness from single passage hits and fixed negative controls.
- [x] Compare unchanged control, sibling deferral and a zero peak threshold under normal and interrupted scoring. Reject any promotion on missing semantic or linked evidence. Track false positives, paired losses, CPU, peak RSS, tokens, evidence size and latency including query embedding.
- [x] Test expired starts and duplicate cross-encoder inputs with independent source IDs. Preserve completed scores and never infer absence from an incomplete pass.
- [x] Review temporal validity, contradictions and provenance offline. Compare upstream implementations and studies. Keep automatic fact inference and persistence out of scope.
- [x] Review, run the full suite and gates, update the backlog, publish and check remote heads. Keep private questions, passages and intermediate stores out of Git.

## Outcome

See [paired results and verification](../../evaluations/2026-12-28-retrieval-validation.md). The historical exclusions were unavailable. Release remains blocked on larger independent conversation labels and confidence calibration. No ranking policy was enabled. The question inventory and source passages remain private benchmark inputs. Tadu tracks the open decisions.
