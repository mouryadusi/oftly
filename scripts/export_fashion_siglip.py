#!/usr/bin/env python3
"""OWNER TOOL, NOT RUN IN THE SANDBOX (no network there): prepares a zero-shot fashion model for OFTLY's recogniser slot.

Needs a machine with internet access and:  pip install torch open_clip_torch onnx onnxruntime
    python3 scripts/export_fashion_siglip.py OUT_DIR [--model hf-hub:Marqo/marqo-fashionSigLIP]

It writes OUT_DIR/model.onnx (the IMAGE encoder), OUT_DIR/text.json (L2-normalisable text embeddings, one prompt-averaged vector per label, for the category
list and each attribute group below) and OUT_DIR/labels.json. Then run on the server:
    OFTLY_RECOGNISER_MODEL=OUT_DIR/model.onnx OFTLY_RECOGNISER_LABELS=OUT_DIR/labels.json
and ALWAYS measure it before enabling it for people:  python3 scripts/eval_recognition.py YOUR_LABELLED_PHOTOS

Before you ship the weights, open the model card and LICENSE file of the exact model you export and confirm commercial use is allowed (see
docs/RECOGNITION_MODEL_EVALUATION.md). This script does not check licences for you. The thresholds below are starting points, not measured values.
"""
import argparse, json, sys
from pathlib import Path

CATEGORIES = {   # OFTLY category id -> descriptions the text encoder embeds (several prompts per label are averaged)
    "shirts": ["a collared button-up shirt", "a dress shirt"], "tshirts": ["a t-shirt", "a crew neck tee"], "tops_blouses": ["a blouse", "a knit top", "a sweater"],
    "pants": ["a pair of trousers", "a pair of chinos"], "jeans_shorts": ["a pair of jeans", "a pair of shorts"], "skirts": ["a skirt"], "dresses": ["a dress"],
    "jackets": ["a jacket", "a blazer"], "coats": ["a long coat", "an overcoat"], "traditional": ["a traditional garment", "a kurta", "a kimono", "a thobe"],
    "sneakers": ["a pair of sneakers", "a pair of trainers"], "formal_shoes": ["a pair of leather dress shoes", "a pair of loafers"], "boots": ["a pair of boots"],
    "sandals": ["a pair of sandals"], "heels": ["a pair of high heels"], "flats": ["a pair of ballet flats"], "bags": ["a handbag", "a backpack"], "watches": ["a wrist watch"],
    "sunglasses": ["a pair of sunglasses"], "jewelry": ["a necklace", "a bracelet", "a pair of earrings"], "belts": ["a belt"],
    "accessories": ["a scarf", "a hat", "a tie"],
}
NON_GARMENT = {   # abstention labels: a closed-set model always names SOME category, so photos of other things need somewhere to land. They map to nothing, so the upload gets no suggestion
    "not_clothing_person": ["a close-up photo of a person's face"], "not_clothing_animal": ["a photo of a pet animal"], "not_clothing_scene": ["a photo of a landscape or a street"],
    "not_clothing_room": ["a photo of a room interior or furniture"], "not_clothing_food": ["a photo of food"], "not_clothing_document": ["a screenshot of text or a document"],
    "not_clothing_empty": ["a blurry, dark or empty photo"],
}
ATTRIBUTES = {   # attribute group -> label -> prompts. Only attributes visible in a single photo; every group has its own confidence floor in labels.json
    "pattern": {"solid": ["a plain solid colour garment"], "striped": ["a striped garment"], "checked": ["a checked plaid garment"], "floral": ["a floral print garment"], "graphic": ["a garment with a graphic print"]},
    "sleeve": {"short": ["a short sleeve garment"], "long": ["a long sleeve garment"], "sleeveless": ["a sleeveless garment"]},
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--model", default="hf-hub:Marqo/marqo-fashionSigLIP")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    import torch, open_clip
    model, _, pre = open_clip.create_model_and_transforms(a.model); model.eval()
    tok = open_clip.get_tokenizer(a.model)
    size = model.visual.image_size[0] if isinstance(model.visual.image_size, (tuple, list)) else model.visual.image_size
    mean, std = list(getattr(model.visual, "image_mean", (0.5, 0.5, 0.5))), list(getattr(model.visual, "image_std", (0.5, 0.5, 0.5)))

    class Enc(torch.nn.Module):
        def __init__(s, m): super().__init__(); s.m = m
        def forward(s, x): return s.m.encode_image(x, normalize=True)
    torch.onnx.export(Enc(model), torch.zeros(1, 3, size, size), str(out / "model.onnx"), input_names=["input"], output_names=["embedding"],
                      dynamic_axes={"input": {0: "n"}, "embedding": {0: "n"}}, opset_version=17)

    def embed(prompts):
        with torch.no_grad():
            v = model.encode_text(tok(prompts), normalize=True).mean(0)
        return (v / v.norm()).tolist()
    text = {"category": {k: embed(v) for k, v in {**CATEGORIES, **NON_GARMENT}.items()}}
    for g, labels in ATTRIBUTES.items():
        text[g] = {k: embed(v) for k, v in labels.items()}
    (out / "text.json").write_text(json.dumps(text))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
    from app.recognise import VALID as valid                      # the category ids the server seeds
    cfg = {"mode": "zero_shot", "text_embeddings": "text.json", "labels": list(CATEGORIES) + list(NON_GARMENT), "map": {k: k for k in CATEGORIES if k in valid},
           "size": size, "mean": mean, "std": std, "resize": "squash", "logit_scale": float(model.logit_scale.exp()) if hasattr(model, "logit_scale") else 100.0,
           "min_confidence": 0.5, "min_margin": 0.15, "attributes": {g: {"min_confidence": 0.7} for g in ATTRIBUTES}}
    (out / "labels.json").write_text(json.dumps(cfg, indent=1))
    print("written to", out, "- now run scripts/eval_recognition.py on labelled photos before enabling")


if __name__ == "__main__":
    sys.exit(main())
