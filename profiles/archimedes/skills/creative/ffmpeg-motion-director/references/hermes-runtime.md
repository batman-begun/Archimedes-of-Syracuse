# Hermes runtime and input boundaries

- Treat skill discovery/loading separately from renderer readiness. Use Python 3.10+ and check Pillow, NumPy, OpenCV (`cv2`), FFmpeg, FFprobe and the `libx264` encoder in the actual interpreter/runtime. Do not assume `python3` is the same interpreter as `python`. Install missing packages only in an authorized, profile-local environment; do not alter Hermes's shared managed environment.
- Keep render invocation explicit. Skill installation and CLI inspection are not requests to render. Preserve the per-batch stop rule.
- Use a fresh project directory in the active profile's resolved scratch workspace. Preserve completed outputs; direct renderer calls replace the named output, so do not point them at unrelated files.
- Accept only trusted, bounded archives. `assets/batch.py` calls `ZipFile.testzip()` before enforcing its accepted-image limits; those limits do not fully bound decompression work on an adversarial archive. Do not present the runner as safe for arbitrary untrusted ZIP uploads.
- Use generated project plans, not unreviewed third-party `source.json`/CSV/checkpoints. Before rendering or packaging an edited plan, require each image/clip filename to be a plain basename, reject absolute paths, separators, dot traversal and symlinks, and verify resolved image/video paths remain in the intended project subdirectories. The bundled runner does not enforce all of these boundaries.
- Review source paths and filenames in exported metadata before sharing. Local rendering is not permission to publish private source names.
