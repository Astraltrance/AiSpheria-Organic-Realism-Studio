# AiSpheria Organic Realism Studio

Windows desktop editor for adjusting skin detail, highlights, sheen and grain in portraits. Preview changes with a split view, refine a mask with a brush, or process a folder. The application uses local image processing.

## Start on Windows

1. Download the Studio ZIP from [Releases](https://github.com/Astraltrance/AiSpheria-Organic-Realism-Studio/releases) and extract it to a writable folder.
2. Install Python 3.13 with Tk and the Windows Python launcher. Run INSTALL.bat to create the local environment and install requirements.
3. Run LAUNCH.bat. Open a copy of a portrait and choose Global, Manual or an automatic mask. Use Export PNG to save to a new file.

CPU processing works without PyTorch. CUDA requires a compatible PyTorch build installed in .venv and a supported NVIDIA driver. The optional Install AI action downloads MediaPipe, Pillow and the Google selfie segmentation model into a separate local environment and models directory. All Skin requires this model. Face Only can use the basic OpenCV detector when AI is unavailable.

## Photographic & Optical Realism in 0.19.0

Try Portrait Lens, Film Shoulder or Analog Portrait. All three new controls start at zero in Neutral and older presets. They respect the active mask. Global treats the entire image.

- Lens softness mixes in a small Gaussian blur of the source before other corrections. It excludes unselected pixels from the blur. Check fine detail at 100% zoom.
- Film shoulder gently compresses display luma above 65% after color correction. It cannot restore clipped detail. Using Natural Light roll-off as well compounds compression.
- Film grain (local) adds repeatable monochrome grain strongest in midtones. Existing global grain adds a second layer outside and inside the mask. Grain patterns can differ at preview and export resolutions.

## Skin Chromatics & Color Science in 0.18.0

Every successful single-image open starts at Neutral with 100% strength and empty history. Batch processing uses its selected settings. Use Protected face to restrict treatment to facial skin.

Chroma, Cool / warm and Green / magenta center at 50. They run after the light controls and before global grain. Soft Chroma reduces saturation, Warm Skin and Cool Skin shift color. All three use the active mask. In Global mode they affect the whole frame. Color adjustments preserve weighted display RGB luma before rounding. This is not linear-light luminance or ICC color management. Near channel limits the editor reduces the correction to fit the available range.

Light, local contrast, skin coverage and image scale vary across photos. Compare at the same zoom and strength with the mask overlay checked. A preset stores parameters and does not normalize the input.

Optional local integration tests read 01.png through 05.png from PrivateTests/Portraits beside the installation directory or STUDIO_TEST_PORTRAITS. They require the AI models and measure hue drift in the R-Y, B-Y plane away from gray. Portraits stay outside the source tree.

## Natural Light in 0.17.0

Start with Protected face and Natural Light. Inspect the result with Split at 100%. Try Soft Highlights for a shiny forehead or Backlit Portrait for deep shadows.

- **Broad shine** detects brighter patches relative to nearby skin. It reduces the effect around strong edges and saturated colors.
- **Highlight roll-off** compresses the brightest tones progressively above 55% weighted RGB luminance.
- **Shadow fill** raises darker regions with a common RGB multiplier while preserving zero black.
- **Protect glints** reduces the effect of the first two controls on small, bright reflections. Switch to Professional to adjust it.

The controls respect the current mask. Global grain remains independent. These are local tonal estimates in display RGB. They cannot reconstruct detail already clipped to white. Earlier presets disable the new treatment.

## Undo and Redo in 0.16.1

Use the toolbar next to Open image, Ctrl+Z to undo and Ctrl+Y or Ctrl+Shift+Z to redo. History includes sliders, preset application, Smart Adjust and mask edits. Each drag or brush stroke counts as one step. History holds up to 50 steps including up to five full-size mask snapshots. Opening another image resets history. A new edit clears redo. Changes to exported files and saved presets are outside this history.

## Anatomical masks in 0.16.0

Open **Mask Tools** and choose **Protected face**, **Forehead**, **Cheeks**, **Nose** or **Chin**. These options also appear in Batch. The original Auto modes are unchanged. If prompted, use **Install / repair AI** to download the Google Face Landmarker model. Studio checks the pinned SHA-256 before use. Model files are separate from the release ZIP.

The skin segmenter identifies facial skin. Face Landmarker runs on CPU and defines the outlines of up to five faces. Studio intersects those outlines with facial skin, excludes eyes, eyebrows and lips, then softens boundaries inward. All detected faces share the selected region. The first mapping runs in a local worker. Switching regions reuses the result for the current image and mask backend. Intermediate files are temporary.

Use **Show mask overlay** to inspect the result. Add skin and Remove skin override the mask, including protected areas. Undo reverses edits and Restore returns to the automatic mask. Switching regions replaces edits. For fully local changes, set Global grain to zero. A missing face leaves local adjustments blocked and batch skips that image with an error.

Small faces, profile views, glasses, hair across the face and strong shadows can affect detection. The inference image is limited to 1024 pixels on its longest side. Region outlines are approximations. Check fine edges at 100% before export.

## Frequency Separation in 0.15.0

Start with **Frequency Natural** on a skin mask. Inspect the result at 100% in Split. **Frequency Soft Light** reduces broad variations more strongly. **Adaptive Skin Detail** adds a small amount of synthetic texture. Select Professional to access all four controls.

- **Fine structure** boosts the highest luminance band.
- **Mid detail** controls the next band independently.
- **Even tone** attenuates broader variations while retaining the low-frequency base.
- **Adaptive pores** adds deterministic synthetic texture in smoother areas. Texture scale and variation are shared with Organic Texture.

The engine uses Gaussian scales of 1.15, 4.5 and 16 original pixels, with gradient and local activity protection. The mask blends the final local adjustment. Global mode affects the whole image. Smooth areas outside the face can also receive synthetic texture if included in the mask. Inspect hair, eyes and lips, then use the manual brush to exclude them. These controls start at zero on older presets.

## Output and updates

Version 0.19.0 preserves PNG alpha on single and batch exports. Output is 8-bit RGB or RGBA. Original metadata, embedded color profiles and higher bit depths are not retained. Keep original files. Global grain also affects areas outside the mask.

Use **Full resolution in Fit** to render at export resolution before shrinking for display. This costs more time and memory. Turn it off to resume the fast 1200 px preview. Disable the mask overlay and select Processed when comparing with an export. The preview displays RGB without compositing alpha.

For updates, close other instances and use the named Studio ZIP from Releases. Keep its original filename. Version 0.13.2 asks for the SHA-256 from the release page. Version 0.14.0 also offers an online check against the official GitHub release digest before installation. This checks file integrity and depends on the authenticity of that page. Back up your installation first. Run INSTALL.bat again if requirements have changed. The updater asks before installing an older version.

Images are read as PNG, JPEG, WebP or TIFF based on their contents, up to 80 megapixels. Change `MAX_PIXELS` in `organic_realism/image_io.py` if you need more and have the memory for it.

### Signed releases

The checksum comes from the same GitHub account as the ZIP. A signature also protects users if that account is taken over. It is off until the maintainer adds a key:

1. Create a key on your own computer and choose a strong passphrase: `ssh-keygen -t ed25519 -f studio-release`. Keep the file `studio-release` offline and never commit it.
2. Paste the contents of `studio-release.pub` into `SIGNING_KEY` in `update.py`.
3. For each release, run `ssh-keygen -Y sign -f studio-release -n organic-realism-studio NAME.zip` and upload `NAME.zip.sig` next to the ZIP.

From then on the updater rejects releases without a valid signature.

## Verification

Run the following from the extracted folder on Windows with a desktop session.

    .venv\Scripts\python.exe -B -m unittest discover -s tests -v
    .venv\Scripts\python.exe -B -m organic_realism.diagnostics

CUDA comparisons require a working CUDA installation. Tk tests require a display. Synthetic fixtures exercise processing and UI behavior. They do not measure photographic quality or segmentation accuracy.

## Local comparisons

Use matching dimensions and the same color profile for both inputs. Convert to 8-bit RGB first. Studio uses pixel values directly. To rank existing Affinity-inspired presets by mean absolute RGB error against your own matching export, run

    .venv\Scripts\python.exe -B -m organic_realism.calibrate original.png affinity.png --mask skin.png

Omit --mask for global processing. The optional mask weights the treatment and reports separate errors inside and outside the 50% contour. For mask overlap and mean symmetric boundary distance in pixels, run

    .venv\Scripts\python.exe -B -m organic_realism.calibrate predicted.png annotated.png --masks

These commands read files locally and print JSON. They do not update presets. See [0.14 baseline measurements and limitations](PERFORMANCE.md) and [release notes](RELEASE_NOTES.md).
