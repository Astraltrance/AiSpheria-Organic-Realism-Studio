# AiSpheria Organic Realism Studio 0.14.0

- Generate noise only when needed. Cache pore texture and shaped grain independently. Release the CUDA renderer when its image engine is discarded.
- Enable **Full resolution in Fit** to check export detail at the size of the viewport. The faster preview remains the default.
- Compare local reference images and mask boundaries with the new calibration command. Existing presets keep their settings.
- Verify the official Studio ZIP against GitHub release metadata or a manually entered SHA-256 before installation. This relies on the trusted release channel and does not provide an independent digital signature.
- Includes Windows benchmark commands, a reproducible CPU/Tensor parity run and six additional regression tests.

Download the named Studio ZIP and extract it to a writable folder. Run INSTALL.bat for a fresh installation and LAUNCH.bat to start. Existing 0.13.2 installations can use Install update with the checksum below. No new runtime dependency is required.

See [performance and quality results](https://github.com/Astraltrance/AiSpheria-Organic-Realism-Studio/blob/v0.14.0/PERFORMANCE.md). Paired Affinity reference exports are still needed for photographic calibration.
