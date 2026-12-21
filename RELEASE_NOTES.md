# AiSpheria Organic Realism Studio 0.16.0

Choose Protected face or isolate the forehead, cheeks, nose or chin in Mask Tools and Batch. The new options combine facial landmarks with the segmentation model, exclude eyes, eyebrows and lips, and feather boundaries inward. Switching regions reuses the current face map. Use the overlay and brush for manual corrections.

The existing automatic modes and presets remain available. Global grain still applies everywhere. For the new modes, select Install / repair AI after updating. Google Face Landmarker downloads separately and runs locally on CPU. GPU skin segmentation and CUDA rendering remain independent options.

Three local portraits yielded five nonempty masks each. Eye, lip and hair sample points were excluded. Two presets per mask passed CPU/CUDA comparison at absolute tolerance 2e-6. These samples do not establish precision on other portraits or complex groups.

Use the named Studio ZIP for Install update. For a fresh installation, extract it to a writable folder and run INSTALL.bat followed by LAUNCH.bat.
