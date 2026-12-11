"""Inference guard: deadline, concurrency cap, pixel limit and counters, with a synthetic provider (these prove the guard, not any model)."""
import io
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import outfit_extract as ox  # noqa: E402


def jpeg(w=64, h=64):
    b = io.BytesIO(); Image.new("RGB", (w, h), (120, 30, 30)).save(b, "JPEG"); return b.getvalue()


class Prov:
    identity = "synthetic"
    def __init__(self, delay=0.0, boom=False): self.delay, self.boom, self.started = delay, boom, threading.Event()
    def find(self, img):
        self.started.set(); time.sleep(self.delay)
        if self.boom: raise RuntimeError("model exploded: secret-path-/models/x")
        W, H = img.size; m = np.zeros((H, W), bool); m[8:56, 8:56] = True
        return [({"key": "shirt", "name": "Shirt", "category": "shirts", "confidence": 0.9, "uncertain": [], "rejected": "", "box_frac": [.1, .1, .9, .9]}, m)]


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    ox.reset_metrics(); ox._pool.update(n=None, sem=None, ex=None)
    for k in ("OFTLY_INFERENCE_CONCURRENCY", "OFTLY_INFERENCE_TIMEOUT", "OFTLY_INFERENCE_QUEUE_WAIT"): monkeypatch.delenv(k, raising=False)
    yield


def use(monkeypatch, prov):
    monkeypatch.setattr(ox.detector_provider, "configured", lambda: prov)


def test_success_is_counted_and_returns_candidates(monkeypatch):
    use(monkeypatch, Prov())
    cands, stages, err = ox.analyse(jpeg())
    assert not err and cands and cands[0]["category"] == "shirts"
    m = ox.inference_metrics()
    assert (m["runs"], m["ok"], m["errors"], m["timeouts"]) == (1, 1, 0, 0) and m["mean_ms"] is not None


def test_a_hung_model_times_out_instead_of_holding_the_request(monkeypatch):
    monkeypatch.setenv("OFTLY_INFERENCE_TIMEOUT", "0.3")
    use(monkeypatch, Prov(delay=1.5))
    t = time.time(); cands, stages, err = ox.analyse(jpeg())
    assert time.time() - t < 1.2 and not cands and "too long" in err
    assert ox.inference_metrics()["timeouts"] == 1
    time.sleep(1.4)                                                                  # the worker finishes and frees its slot
    use(monkeypatch, Prov()); assert not ox.analyse(jpeg())[2]


def test_a_busy_model_refuses_extra_work_instead_of_queueing_forever(monkeypatch):
    monkeypatch.setenv("OFTLY_INFERENCE_TIMEOUT", "5"); monkeypatch.setenv("OFTLY_INFERENCE_QUEUE_WAIT", "0.2")
    slow = Prov(delay=1.0); use(monkeypatch, slow)
    th = threading.Thread(target=lambda: ox.analyse(jpeg())); th.start(); assert slow.started.wait(2)
    cands, stages, err = ox.analyse(jpeg())
    assert not cands and "busy" in err and ox.inference_metrics()["busy"] == 1
    th.join()


def test_model_errors_are_generic_and_leak_no_paths(monkeypatch):
    use(monkeypatch, Prov(boom=True))
    cands, stages, err = ox.analyse(jpeg())
    assert not cands and err == "The detection model failed on this photo."
    assert "secret-path" not in repr(stages) and ox.inference_metrics()["errors"] == 1


def test_oversized_pixel_count_is_refused_before_decoding(monkeypatch):
    use(monkeypatch, Prov()); monkeypatch.setattr(ox, "MAX_PIXELS", 1000)
    cands, stages, err = ox.analyse(jpeg(64, 64))
    assert not cands and "too large" in err and ox.inference_metrics()["runs"] == 0


def test_status_reports_counters_without_personal_data(monkeypatch):
    use(monkeypatch, Prov()); ox.analyse(jpeg())
    s = ox.status()
    assert s["available"] and s["inference"]["ok"] == 1
    assert set(s["inference"]) == {"runs", "ok", "errors", "timeouts", "busy", "last_ms", "mean_ms", "concurrency", "timeout_s", "queue_wait_s"}
