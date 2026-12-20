# AiSpheria Organic Realism Studio

Windows desktop editor for adjusting skin detail, highlights, sheen and grain in portraits. Preview changes with a split view, refine a mask with a brush, or process a folder. The application uses local image processing.

## Start on Windows

1. Download the Studio ZIP from [Releases](https://github.com/Astraltrance/AiSpheria-Organic-Realism-Studio/releases) and extract it to a writable folder.
2. Install Python 3.13 with Tk and the Windows Python launcher. Run INSTALL.bat to create the local environment and install requirements.
3. Run LAUNCH.bat. Open a copy of a portrait and choose Global, Manual or an automatic mask. Use Export PNG to save to a new file.

CPU processing works without PyTorch. CUDA requires a compatible PyTorch build installed in .venv and a supported NVIDIA driver. The optional Install AI action downloads MediaPipe, Pillow and the Google selfie segmentation model into a separate local environment and models directory. All Skin requires this model. Face Only can use the basic OpenCV detector when AI is unavailable.

## Output and updates

Version 0.13.2 preserves PNG alpha on single and batch exports. Output is 8-bit RGB or RGBA. Original metadata, embedded color profiles and higher bit depths are not retained. Keep original files. Global grain also affects areas outside the mask.

For updates, close other instances and use the Studio release asset, not GitHub's automatic source archive. Starting with 0.13.2 the updater requests the SHA-256 printed on the trusted release page. This checks file integrity and depends on the authenticity of that page. Back up your installation first. Run INSTALL.bat again if requirements have changed.

## Verification

Run the following from the extracted folder on Windows with a desktop session.

    .venv\Scripts\python.exe -B -m unittest discover -s tests -v
    .venv\Scripts\python.exe -B -m organic_realism.diagnostics

CUDA comparisons require a working CUDA installation. Tk tests require a display. Synthetic fixtures exercise processing and UI behavior. They do not measure photographic quality or segmentation accuracy.

See [release notes](RELEASE_NOTES.md).
