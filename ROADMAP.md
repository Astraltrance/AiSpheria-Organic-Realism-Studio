# AiSpheria Organic Realism Studio

## Development plan

Preserve identity, keep processing local and reproducible, and protect original files. Use AI for analysis and masks. Describe synthetic texture explicitly. Retain the existing Affinity presets for compatibility. Further Affinity matching is on hold.

| Version | Focus | Acceptance |
|---|---|---|
| 0.14 | Rendering performance and preview fidelity | Baseline recorded in PERFORMANCE.md |
| 0.15 | Frequency separation and adaptive texture | Independent masked controls, edge protection, CPU/CUDA agreement, responsive resizing |
| 0.16 | Anatomical face mapping | Separate facial regions and protect eyes, lips and hair with manual overrides |
| 0.17 | Natural light and specular processing | Reduce waxy sheen while preserving natural reflections and light direction |
| 0.18 | Skin Chromatics & Color Science | Separate luminance and color adjustments and measure hue drift |
| 0.19 | Photographic and optical realism | Optional grain, highlight roll-off and lens softness with neutral defaults |
| 0.20 | Adaptive presets and quality analysis | Explain proposed settings and require user approval before application |
| 0.21 | Performance and usability | Profile larger images, latency, memory and multi-monitor DPI |
| 0.22 | Release candidate | Verify installation, update recovery, regressions and user acceptance |
| 1.0 | Standalone Windows application | Validate a clean installation without a preinstalled Python runtime |

## 0.20 recommendation — adaptive preset strength

Keep Neutral on open. Offer an opt-in analysis of the selected skin area before applying a preset. Estimate exposure, highlight coverage, local contrast, texture, mask coverage and face scale. Suggest a strength for the selected preset and explain which measurements influenced it. Show the original and suggested results side by side, allow manual adjustment and require explicit approval. Keep the saved preset unchanged and make application undoable. Warn about empty or unreliable masks.

Compare fixed and suggested strength on the five local portraits. Record masked changes, clipping, hue drift and texture retention. Check visually for excessive smoothing across lighting conditions and skin tones.

## Earlier milestones

0.1–0.6 introduced editing, comparison, presets and masks. 0.7–0.10 added segmentation, advanced detail controls, hybrid CUDA and photographic grain. 0.11–0.13 introduced analysis, batch processing and the adaptive workspace. ComfyUI integration remains optional.
