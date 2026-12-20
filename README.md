# AiSpheria Organic Realism Studio

Windows desktop editor for adjusting skin detail, highlights, sheen and grain in portraits. Preview changes with a split view, refine a mask with a brush, or process a folder. The application uses local image processing.

## Start on Windows

1. Download the Studio ZIP from [Releases](https://github.com/Astraltrance/AiSpheria-Organic-Realism-Studio/releases) and extract it to a writable folder.
2. Install Python 3.13 with Tk and the Windows Python launcher. Run INSTALL.bat to create the local environment and install requirements.
3. Run LAUNCH.bat. Open a copy of a portrait and choose Global, Manual or an automatic mask. Use Export PNG to save to a new file.

CPU processing works without PyTorch. CUDA requires a compatible PyTorch build installed in .venv and a supported NVIDIA driver. The optional Install AI action downloads MediaPipe, Pillow and the Google selfie segmentation model into a separate local environment and models directory. All Skin requires this model. Face Only can use the basic OpenCV detector when AI is unavailable.

## Output and updates

Version 0.14.0 preserves PNG alpha on single and batch exports. Output is 8-bit RGB or RGBA. Original metadata, embedded color profiles and higher bit depths are not retained. Keep original files. Global grain also affects areas outside the mask.

Use **Full resolution in Fit** to render at export resolution before shrinking for display. This costs more time and memory. Turn it off to resume the fast 1200 px preview. Disable the mask overlay and select Processed when comparing with an export. The preview displays RGB without compositing alpha.

For updates, close other instances and use the named Studio ZIP from Releases. Keep its original filename. Version 0.13.2 asks for the SHA-256 from the release page. Version 0.14.0 also offers an online check against the official GitHub release digest before installation. This checks file integrity and depends on the authenticity of that page. Back up your installation first. Run INSTALL.bat again if requirements have changed.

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

These commands read files locally and print JSON. They do not update presets. See [measurements and limitations](PERFORMANCE.md) and [release notes](RELEASE_NOTES.md).
