"""Gemini image understanding for DEVELOPMENT EXPERIMENTS ONLY. It is deliberately not part of the product.

Why it must stay out of the request path (from Google's Gemini API Additional Terms, read 2026-12-04, https://ai.google.dev/gemini-api/terms-archive/terms_10_17_25):
unpaid-tier prompts, images and outputs may be used to improve Google's products and be read by human reviewers; the terms say not to submit sensitive,
confidential or personal information to the unpaid services; and only paid services may be used for users in the EEA, Switzerland and the UK.
A person's outfit photo is personal data. So:
  * nothing under backend/app imports this module except this file (tests/test_recognition_architecture.py enforces it),
  * it is used only by scripts/gemini_dev_probe.py on a dataset YOU created or are licensed to use, never on an upload,
  * it refuses to run on a hosted platform, without OFTLY_ALLOW_THIRD_PARTY_AI_DEV=1, or without a key in the environment,
  * the key is read from GEMINI_API_KEY only; it is never written to a file, logged, or sent to the app; the iOS project contains no key,
  * photos are re-encoded as small JPEGs with all metadata (EXIF/GPS) removed before leaving the machine,
  * its answers are advisory comparison data; they are never ground truth and never create wardrobe items.
The model name has no default: choose a current one from Google's documentation, and check its price and free-tier limits there yourself."""
import base64
import io
import json
import os
import urllib.request

from PIL import Image, ImageOps

from . import config

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PROMPT = ("List every separate garment, shoe or accessory visible on the person or in the photo. Reply with JSON only: "
          '[{"name": str, "category": str, "colour": str, "confidence": 0-1}]. Do not guess brands or materials you cannot see.')


class GeminiDevRefused(RuntimeError):
    pass


def check_allowed(env=None):
    env = os.environ if env is None else env
    if any(env.get(m) for m in config.HOSTED_ENV_MARKERS):
        raise GeminiDevRefused("Refusing to run on a hosted server: Gemini is a development tool and must not see user photos.")
    if env.get("OFTLY_ALLOW_THIRD_PARTY_AI_DEV") != "1":
        raise GeminiDevRefused("Set OFTLY_ALLOW_THIRD_PARTY_AI_DEV=1 to confirm you are sending only photos you own or are licensed to use.")
    if not env.get("GEMINI_API_KEY"):
        raise GeminiDevRefused("GEMINI_API_KEY is not set in the environment.")
    if not env.get("OFTLY_GEMINI_MODEL"):
        raise GeminiDevRefused("OFTLY_GEMINI_MODEL is not set (no default is assumed).")


def sanitise(data: bytes, side=1024) -> bytes:
    """Fresh JPEG, orientation applied, every metadata block dropped, longest side capped."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); im.thumbnail((side, side))
    out = io.BytesIO(); im.save(out, "JPEG", quality=85)              # Pillow writes no EXIF unless asked
    return out.getvalue()


def describe(data: bytes, opener=urllib.request.urlopen):
    check_allowed()
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(sanitise(data)).decode()}}]}],
                       "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode()
    req = urllib.request.Request(ENDPOINT.format(model=os.environ["OFTLY_GEMINI_MODEL"]), data=body, method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with opener(req, timeout=60) as r:
        payload = json.loads(r.read())
    text = payload["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)
