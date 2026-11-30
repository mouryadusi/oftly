# Recognition model integration report

**Status: no recognition model is supplied or integrated. Automatic clothing recognition does not work in this release and is not advertised.**

* The server reads `OFTLY_SEGMENTER_MODEL` / `OFTLY_SEGMENTER_LABELS` (and optional `OFTLY_RECOGNISER_*`). With none set, `/api/recognition/status` and `/api/extract/status` report that recognition is unavailable and `/api/log-outfit` and `/api/extract` write nothing. Tests that exercise the pipeline use a **synthetic colour segmenter that is for tests only**; it is never loaded in production.
* What a real model would give: category and colours from a photo. Nothing else is inferred. OFTLY does not invent fabric, collar, sleeves, fit or silhouette. Those fields are typed in by the person.
* The iOS app offers manual garment entry (name, category, colour, brand, fabric, formality, optional photo) and states that it does not guess details from photos. It has no photo-to-outfit logging screen, because that feature depends on the model.
* Photo uploads with the camera or library work independently of recognition.
* **Licence:** `MODELS_AND_LICENSES.md` lists the rules. Only use a model you are licensed to ship; record its name, version, licence and source here before release.
* **Owner action:** supply a licensed ONNX segmentation model and label file, set the two variables, then run the real-photo evaluation described in `RECOGNITION.md` (loading, real clothing photos, inference time on your hardware, invalid and unsupported images). None of that has been run.
