"""Concrete bindings for the detector/segmenter slots. IMPORTED ONLY WHEN OFTLY_DETECTOR IS SET; needs torch (heavy) which OFTLY does not require otherwise.

STATUS: **UNVERIFIED.** Written against the public APIs of Hugging Face `transformers` (Grounding DINO) and Meta's `sam2` package, but never executed:
this build environment has no torch, no network and no weights. Run `python3 scripts/smoke_detector.py PHOTO.jpg` on the target machine before relying on it.
Weights are loaded from LOCAL directories only (never downloaded at request time, so a user's photo path cannot trigger an outbound fetch, and the exact
files whose licences you checked are the files that run).

  OFTLY_DETECTOR=grounding_dino_sam2
  OFTLY_GDINO_DIR=/models/grounding-dino-tiny          (a transformers-format directory)
  OFTLY_SAM2_CHECKPOINT=/models/sam2.1_hiera_tiny.pt   OFTLY_SAM2_CONFIG=configs/sam2.1/sam2.1_hiera_t.yaml
  OFTLY_DETECTOR_THREADS=2                              (optional torch CPU threads)"""
import os


def build(kind):
    if kind != "grounding_dino_sam2":
        raise LookupError(f"Unknown OFTLY_DETECTOR '{kind}'. Supported: grounding_dino_sam2.")
    gdir, ckpt, conf = os.environ.get("OFTLY_GDINO_DIR", ""), os.environ.get("OFTLY_SAM2_CHECKPOINT", ""), os.environ.get("OFTLY_SAM2_CONFIG", "")
    if not (os.path.isdir(gdir) and os.path.isfile(ckpt) and conf):
        raise LookupError("Set OFTLY_GDINO_DIR (a directory), OFTLY_SAM2_CHECKPOINT (a file) and OFTLY_SAM2_CONFIG.")
    import torch
    torch.set_num_threads(int(os.environ.get("OFTLY_DETECTOR_THREADS", "2")))
    return _GroundingDino(gdir), _Sam2(conf, ckpt), f"grounding-dino@{os.path.basename(gdir.rstrip('/'))} + sam2@{os.path.basename(ckpt)}"


class _GroundingDino:
    def __init__(self, path):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        self.processor = AutoProcessor.from_pretrained(path, local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(path, local_files_only=True).eval()

    def detect(self, img, prompts):
        import torch
        text = " ".join(p.lower().strip(" .") + "." for p in prompts)            # Grounding DINO expects lower-case phrases ending in '.'
        inputs = self.processor(images=img, text=text, return_tensors="pt")
        with torch.no_grad():
            out = self.model(**inputs)
        res = self.processor.post_process_grounded_object_detection(out, inputs.input_ids, threshold=0.2, text_threshold=0.2, target_sizes=[img.size[::-1]])[0]
        names = res.get("text_labels", res.get("labels", []))                    # key name differs between transformers versions
        known = {p.lower(): p for p in prompts}
        dets = []
        for s, n, b in zip(res["scores"].tolist(), names, res["boxes"].tolist()):
            p = known.get(str(n).strip(" .").lower())                          # a phrase that is not exactly one of OUR prompts is ignored, not guessed at
            if p:
                dets.append({"prompt": p, "score": float(s), "box": tuple(float(x) for x in b)})
        return dets


class _Sam2:
    def __init__(self, config, ckpt):
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
        self.pred = SAM2ImagePredictor(build_sam2(config, ckpt, device="cpu"))
        self._for = None

    def mask(self, img, box):
        import numpy as np
        if self._for is not img:
            self.pred.set_image(np.asarray(img.convert("RGB"))); self._for = img
        masks, _scores, _ = self.pred.predict(box=np.array(box, dtype=np.float32), multimask_output=False)
        return masks[0] > 0
