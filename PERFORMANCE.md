# Studio 0.14.0 measurements

Windows, NVIDIA GeForce RTX 3080 10 GB, Python 3.13.14, NumPy 2.5.5 and PyTorch 2.10.0+cu128. CPU rendering uses NumPy and OpenCV. CUDA is hybrid and includes the transfer of results back to the CPU.

## Time to first result per image

Milliseconds for a new engine and one global render after two warmup images. Input generation, Tk, segmentation, file decoding and PNG encoding are excluded. Medians and 95th percentiles are descriptive samples, with 10 measurements per row and version at 1200 × 800. The same benchmark ran against the installed 0.13.2 code and the 0.14.0 engine.

| Device | Preset | 0.13.2 p50 | 0.14.0 p50 | 0.13.2 p95 | 0.14.0 p95 |
|---|---|---:|---:|---:|---:|
| CPU | Organic Ultra | 68.74 | 61.17 | 74.26 | 67.34 |
| CPU | Photographic Finish | 114.56 | 76.52 | 133.24 | 84.20 |
| CUDA | Organic Ultra | 42.28 | 40.58 | 45.77 | 50.95 |
| CUDA | Photographic Finish | 68.09 | 41.52 | 71.47 | 46.71 |

Photographic Finish benefits from skipping the pore calculation. Organic Ultra CUDA p95 increased in this sample. More runs are needed to distinguish a tail-latency regression from background load.

## 100 successive engine replacements

25 samples per row, alternating resolutions, no forced garbage collection. These are synthetic rendering tests without the GUI.

| CUDA | Preset | p50 ms | p95 ms |
|---|---|---:|---:|
| 3840 × 2160 | Organic Ultra | 345.27 | 415.31 |
| 5120 × 2880 | Organic Ultra | 618.72 | 697.63 |
| 3840 × 2160 | Photographic Finish | 409.07 | 473.25 |
| 5120 × 2880 | Photographic Finish | 712.97 | 809.10 |

Process private bytes sampled after each image went from 3.947 GB to 4.144 GB with a maximum sample of 4.153 GB. This includes the runtime and allocator. PyTorch live allocations with each result present ranged from 200 to 472 MB. Peak allocation was 1.239 GB. After releasing each engine and result, live PyTorch allocation was zero and reserved memory remained 2.034 GB. These decimal figures exclude other GPU clients. They cannot rule out longer-term leaks or measure transient process RAM peaks.

## Quality checks

- 100 seeds (14000–14099), 30 presets and two tensor backends yielded 6,000 comparisons to NumPy. Maximum absolute error was 1.1921e-7 with zero failures at 2e-6 absolute tolerance. The historical intermittent excursion did not recur. Two of 30,720,000 RGB pixel comparisons differed after 8-bit rounding, both Torch CPU. Seed 14038, Affinity V4 Analog, y=42 x=69 and seed 14039, Affinity V2 Medium, y=22 x=28. Both cases had maximum float error 5.96e-8.
- Three local 1024 × 1024 portraits, 30 presets each. Global CPU results matched 0.13.2 exactly. Using MediaPipe All Skin masks, CPU and CUDA produced identical rounded RGB pixels across all 90 comparisons. With global grain disabled, pixels under zero mask were unchanged.
- Face Only masks compared with approximate hand-drawn facial outlines yielded IoU 0.914, 0.913 and 0.865. Symmetric mean edge distances were 4.4, 12.4 and 9.9 pixels. These coarse polygons include facial features. They are unsuitable for estimating eye, lip or hair protection. This small sample does not establish population accuracy.
- A masked synthetic 1440 × 960 fixture checks full-resolution Fit against the quantized export computation followed by the same thumbnail operation. Fast Fit remains approximate.
- No paired Affinity exports were supplied. A synthetic known-target test checks the comparison tool. Existing Affinity-inspired preset values remain provisional.

## Reproduce the synthetic runs

Run in the Studio environment with PyTorch installed on Windows.

    python -B -m organic_realism.benchmark
    python -B -m organic_realism.benchmark --cuda
    python -B -m organic_realism.benchmark --cuda --count 100
    python -B -m organic_realism.benchmark --parity --count 100
