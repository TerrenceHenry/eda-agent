# Altium Designer 21.4.1.30 verification history

These results apply to the named builds. See [release verification](RELEASE_VERIFICATION.md) for the current test procedure.

The native results below identify the builds tested. The fork integrates upstream's published `v0.8.2` tag in `0.8.2.post2`.

## Native verification of the merged fork (2026-11-25)

The [historical build](FORK_MAINTENANCE.md#historical-native-test-builds)
from fork commit `64c230a` passed on Altium Designer 21.4.1.30. The trial used a fresh
Altium process, verified the running unit stamps and used disposable
boards and libraries.

- Separate pad expansions of 4 and 6 mil and via hole-edge relief of
  7 mil per side persisted after reopening. An unsupported custom pad
  shape was refused without changing the pad.
- A comments-only change affected just the three selected components.
  Repeating the request made no changes. Saved-file readback checked
  all 447 component records and confirmed their designator states.
- A STEP body moved by +100/+200 mil within 0.01 mil on all four bounds.
  The layer and 50 mil model Z offset were verified after reopening.
- A fresh footprint library reopened with matching pad geometry and
  embedded STEP metadata. Altium refused a repeat export to the open
  destination. The source and output hashes remained the same.
- Screenshot capture produced a valid PNG of the scratch STEP board.
  The bridge answered a subsequent ping.

The original workspace, settings and bridge were restored and verified
after the trial. The following sections record results for earlier builds.

[Historical verification record](https://github.com/TerrenceHenry/eda-agent/commit/b50c30c807adff7352e934b05c8bc7b851d28792).

## Local filtered-label guard assessment (2026-11-08)

This section supersedes the historical blanket AD21 refusal below. A filtered
Continue inside Try/Except was removed in favor of conditional collection and
one common iterator advance. The internal interpreter failure is not proven.
Only exact AD21 build 21.4.1.30 is exempted from the older-host guard; other
AD21/earlier and unknown versions still refuse before board access. Existing
AD22+ behavior is unchanged. Native AD25/26 coverage is not claimed.

Disposable 447-component validation covered all four name/comment combinations,
idempotency, exact/case-sensitive filtering, duplicate tokens, no matches, and
missing/invalid parameters. Independent comments-only readback confirmed only
three selected comments changed and every name remained shown. Final enabled
handler, persistence and existing-chat verification are recorded in local
assessment artifacts. No production project is a mutation fixture.

## Pad and mask candidate verification (2026-11-07)

This candidate completes the version-aware custom-pad and advanced mask paths.
Custom shapes and separate/bottom/hole-edge mask fields have separate capability
helpers, both currently requiring AD25 or later. The evidence is upstream issues
[#118](https://github.com/salitronic/eda-agent/issues/118) and
[#59](https://github.com/salitronic/eda-agent/issues/59),
[#60](https://github.com/salitronic/eda-agent/issues/60),
[#61](https://github.com/salitronic/eda-agent/issues/61), all reporting AD25.8.1.18.
These are tested-known floors, not proof that every older release lacks each API.

All custom-shape readers guard identifier resolution, including generic board
and layout readers. Unrecognized shapes report unknown rather than round.
Unsupported explicit advanced mask writes refuse before mutation; legacy top
mask and paste paths remain available. Unknown mask fields stay null, and layout
mask analysis reports unavailable rather than a false clear verdict. Via hole-edge
writes use the verified via-to-pad-to-primitive interface route.

At the time of this pad/mask verification, the AD21 bulk-label refusal and
stack-manager gate remained in place. The label assessment above supersedes
that blanket refusal. Native AD25/26 acceptance is not claimed.

### Candidate native validation

AD21.4.1.30 on 2026-11-07; only disposable copies or newly created neutral
fixtures were tested. The installed script project was backed up, installed
and Altium restarted; all ten reported unit stamps match the deployed files
and the version matches this candidate.

- Board, generic and library readers return the three fixture pad shapes and
  null for unavailable bottom/separate/hole-edge mask data. Requests mixing a
  geometry change with any unsupported mask field reject before changing pad
  geometry. Legacy top mask writes read back 3 mil. Property-looking text is
  accepted as text, rather than falsely triggering the capability preflight.
- An explicitly manual 3 mil top mask reads as [3, null] in the layout model.
  The live Python reader marks mask analysis unavailable; sliver checks and via
  mask inference give no verdict and direct opening geometry refuses unknown
  data. Unknown pad shape tokens also cannot become rectangular copper.
- A fresh library export was closed and reopened from disk. All three pads and
  the embedded STEP body metadata match the source; the source library hash
  stays unchanged.
- Two STEP bodies imported into a new board and saved under this candidate
  preserve requested XY offsets and Z=50 mil versus Z=0. Independent saved-file
  reads of MODEL.3D.DZ and both body extents agree; the model cache stores
  DZ=500000 versus 0 internal units. This is persisted-state verification, not
  a rendered 3D inspection.
- All three stack-manager entry points refuse AD21 without calling the SDK.
  The legacy dielectric setter changes the disposable physical stack and
  reports manager synchronization unsupported/skipped. The bridge remains
  responsive after each refusal.
- AD21 bulk label refusal is retained. Isolated NameOn/CommentOn reads and
  writes, modification notifications and invalidation passed. On a copied
  447-component assembly, both snapshot-first and original iterator-mutation
  standalone diagnostics completed for two target labels. The prior bridge
  hang was not reproduced, so these results do not establish its root cause or
  justify enabling the bulk command.

Native AD25/26, supported-host stack-manager synchronization, and rendered 3D
inspection remain unverified. Windows Security was not changed. The firewall
prompt could not be targeted by the available computer controls. Local evidence
includes private design information and must not be published; use neutral
fixtures and a redacted summary for any upstream report.

Offline check results are recorded with the final validation artifacts.

## Prior revision verification

This revision addresses the AD21 incident paths: reject unsupported stack-manager
SDK calls before entering them, export a footprint through a fresh library,
gate newer pad-shape/cache members, translate STEP bodies through primitive
bounds rather than unsupported x/y members, refuse bulk label changes on AD21
and snapshot components before toggling their labels on newer hosts, and bound
window capture in a disposable process. Regression
checks do not establish native Altium compatibility; record scratch-document
verification separately below.

AD21 scratch verification (2026-11-07): the deployed unit stamps and
`application.ping` confirmed the patched scripts. Two STEP imports into a
new free PCB passed XY bounds readback: authored coordinates at zero offset,
then a 100/200 mil translation with a 50 mil model Z setting. The PCB saved
normally, demonstrating the transaction closed. The model Z value was written,
not independently measured. All three manager SDK entry points returned
`UNSUPPORTED` and direct physical-stack reading continued to work.

The first iterator-only visibility fix still hung a disposable full-assembly
copy. This is why the final revision refuses the entire bulk visibility
command on AD21 and earlier before accessing any board. Its internal hang
cause remains undetermined. The new capture worker returned false in 5.19 s
against that hung window and left no child process behind. Altium was left
open for user-controlled recovery. After recovery, the final visibility
refusal returned in 0.063 s on the same disposable assembly, followed by a
successful ping. A scratch dielectric write/read/restore succeeded with the
manager sync explicitly skipped. The patched pad query read three pads
(SMD, drilled and slotted) without a script fault.

Native export verification used a fresh library containing only the requested
footprint. After closing and reopening the exported file, all three pad
records and the STEP body record matched the source exactly; the saved source
library hash was unchanged. This exposed a residual bridge edit marker after
save; the exporter now clears it only after the fresh output exists. A second
fresh export then closed normally without discarding changes and reopened
with matching geometry. Live unit stamps matched the final deployed build.
Responsive window capture also succeeded in 0.656 s. Scratch documents were
closed and the polling loop detached with zero save attempts. No project
design file was changed. These runs cover AD21; newer host behavior remains
subject to its own native verification.

Capture timeout cleanup also covers Windows venv launcher descendants. The
real-process regressions exercise both a stalled worker and a worker spawning
a further stalled child; cleanup terminates descendants before the parent and
allows at most two additional seconds to wait for exits.

Final required check (`scripts/check.py --base HEAD`): 2,290 passed,
60 skipped and 35 subtests passed; Pascal lint: zero errors and warnings.
The ignored monolithic build was regenerated from the current units before
the clean run. Skipped checks do not establish native acceptance.

After reconnecting the desktop MCP client, verification through that chat's
own tools confirmed the Python fixes too: a dry-run stack sync returned
`supported=false, skipped=true` rather than raising the unsupported-SDK error.
A successful screenshot spawned the new `eda_agent.ui.ocr` worker under the
chat's MCP process, and the worker exited cleanly. An earlier fresh standalone
MCP check had passed, but the existing chat still used its previous Python
process until the host restart and next-turn refresh; the final check used
the actual reconnected chat. All 399 protected project/design file hashes
matched their original baseline. Private design files, images, scratch
fixtures and machine-specific logs are excluded from the change set.

Fork build `0.8.1.post1` removes the sponsorship banner and heart from the
status window. Background update checks are disabled by default; manual
checks remain available. After deploying, verify the log tab has no
sponsorship controls and the Python process has no `eda-agent-update-check`
thread when `EDA_AGENT_UPDATE_CHECK` is unset or `0`.

### Additional historical native acceptance

The [follow-up evidence on upstream PR #265](https://github.com/salitronic/eda-agent/pull/265#issuecomment-6726597316)
records additional AD21.4.1.30 tests for contribution commit
`683ee0d26083c3162620507bb6b74f15eefbd4af`, on disposable libraries:

- Unsaved description and height changes in a named, disk-backed source
  survived export and reopening (height 7.25 mm).
- The embedded STEP solid rendered visibly after reopening the export.
- The exported embedded STEP payload was byte-identical to the source:
  15,415 bytes, matching SHA-256 and verified Altium checksum.

These additional results qualify the earlier scope limits for that one
fixture. The exact candidate export handler was temporarily hosted in the
compatibility runtime, with Python tools from the candidate checkout.
Rendering was checked through the native UI because the installed generic
view-switch command returned NO_PCB for the library. The original handler
was restored byte-for-byte, polling health was verified, and protected
project/design files were unchanged.

No full upstream runtime deployment, never-saved untitled source library,
AD25/26 acceptance or fresh full-suite run was verified by this follow-up.
