# AiSpheria Organic Realism Studio 0.13.2

- Export waits for a valid mask selection. A failed automatic mask requires confirmation to export without local processing. Closing the window waits for active work.
- Single-image PNG export writes a temporary file before replacing the destination. Single and batch exports preserve alpha.
- Failed image loads preserve the previous session, including mask undo. Invalid local preset files no longer prevent startup and are protected against accidental replacement.
- A compact toolbar provides additional commands under More. Zoom accepts bare percentages consistently and checks display size before full rendering.
- Global grain transitions gradually around roughness 50. Default grain remains unchanged. Custom settings near the default can render differently.
- The ZIP updater checks required modules, expanded size and a release checksum. The checksum is not a digital signature.
- Regression tests cover delayed masks, write failures, close handling, preset recovery, toolbar scaling, grain continuity, alpha, batch names and update rollback.

Remaining validation includes physical multi-monitor DPI changes, long-duration memory use, annotated portrait masks and the previously intermittent CPU/Tensor discrepancy.
