"""TEST-ONLY: hand-encodes a tiny ONNX classifier (mean colour -> 4 logits) so the recognition PLUMBING can be tested without the `onnx` package or any trained model.
It classifies by dominant colour channel. It says NOTHING about clothing-recognition accuracy."""
import struct


def _v(n):
    out = b""
    while True:
        b = n & 0x7F; n >>= 7
        out += bytes([b | (0x80 if n else 0)])
        if not n: return out
def _k(field, wire): return _v(field << 3 | wire)
def _ld(field, data): return _k(field, 2) + _v(len(data)) + data
def _int(field, n): return _k(field, 0) + _v(n)
def _s(field, text): return _ld(field, text.encode())


def _value_info(name, dims):
    shape = b"".join(_ld(1, _int(1, d)) for d in dims)
    tensor_t = _int(1, 1) + _ld(2, shape)
    return _s(1, name) + _ld(2, _ld(1, tensor_t))


def build(size=8, weights=None):
    """weights: 3 rows (R,G,B) x N columns. Default: column0 reddish, column1 bluish, column2 greenish, column3 neutral."""
    W = weights or [[8, -8, -8, 0], [-8, -8, 8, 0], [-8, 8, -8, 0]]
    n = len(W[0]); raw = b"".join(struct.pack("<f", float(W[r][c])) for r in range(3) for c in range(n))
    w_t = _int(1, 3) + _int(1, n) + _int(2, 1) + _s(8, "W") + _ld(9, raw)
    attr_axes = _s(1, "axes") + _int(20, 7) + _int(8, 2) + _int(8, 3)
    attr_keep = _s(1, "keepdims") + _int(20, 2) + _int(3, 0)
    node1 = _s(1, "input") + _s(2, "m") + _s(3, "mean") + _s(4, "ReduceMean") + _ld(5, attr_axes) + _ld(5, attr_keep)
    node2 = _s(1, "m") + _s(1, "W") + _s(2, "logits") + _s(3, "mm") + _s(4, "MatMul")
    graph = _ld(1, node1) + _ld(1, node2) + _s(2, "synthetic") + _ld(5, w_t) + _ld(11, _value_info("input", [1, 3, size, size])) + _ld(12, _value_info("logits", [1, n]))
    return _int(1, 8) + _s(2, "oftly-test") + _ld(7, graph) + _ld(8, _int(2, 13))


def build_seg(prototypes, size=64, k=30.0):
    """TEST-ONLY segmenter: a 1x1 convolution that gives every pixel the class of the NEAREST prototype colour (R,G,B in 0..1).
    It proves the extraction PLUMBING (mask -> cut-out -> alpha -> save). It recognises nothing about real clothing."""
    n = len(prototypes)
    w = b"".join(struct.pack("<f", k * prototypes[c][ch]) for c in range(n) for ch in range(3))
    b = b"".join(struct.pack("<f", -k * sum(v * v for v in prototypes[c]) / 2) for c in range(n))
    w_t = b"".join(_int(1, d) for d in (n, 3, 1, 1)) + _int(2, 1) + _s(8, "W") + _ld(9, w)
    b_t = _int(1, n) + _int(2, 1) + _s(8, "B") + _ld(9, b)
    attr = _s(1, "kernel_shape") + _int(20, 7) + _int(8, 1) + _int(8, 1)
    node = _s(1, "input") + _s(1, "W") + _s(1, "B") + _s(2, "logits") + _s(3, "conv") + _s(4, "Conv") + _ld(5, attr)
    graph = _ld(1, node) + _s(2, "synthetic-seg") + _ld(5, w_t) + _ld(5, b_t) + _ld(11, _value_info("input", [1, 3, size, size])) + _ld(12, _value_info("logits", [1, n, size, size]))
    return _int(1, 8) + _s(2, "oftly-test") + _ld(7, graph) + _ld(8, _int(2, 13))
