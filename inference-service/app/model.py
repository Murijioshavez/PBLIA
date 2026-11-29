"""PatchCore-style anomaly detector (scope b: verdict + bounding boxes).

Pipeline
  1. Preprocess: EXIF-aware RGB, letterbox to a square of `image_size` px,
     ImageNet normalisation.
  2. Model: frozen ImageNet ResNet-18 (exported once to ONNX, served with
     ONNX Runtime). Features from layer2 and layer3 are brought to the same
     grid, locally averaged (3x3) and concatenated: one 384-d descriptor per
     8x8-pixel patch.
  3. Anomaly map: distance from every patch to its nearest neighbour in a
     memory bank built only from OK images (Roth et al., CVPR 2022).
  4. Postprocess: image score = max of the smoothed map; verdict = score >
     threshold; regions of the map above a pixel threshold become bounding
     boxes, mapped back to original-image pixels.

Only OK images are needed to train, which is why this scope fits the data we
actually have (no labelled defects).
"""

from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
BACKBONE = Path(os.getenv("BACKBONE_PATH", ROOT / "models" / "backbone" / "resnet18_l2l3.onnx"))
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)
PAD_COLOR = (124, 116, 104)  # roughly the inspection table, so padding looks "normal"


@dataclass
class Letterbox:
    scale: float
    pad_x: int
    pad_y: int
    original_size: tuple[int, int]  # (w, h) of the image that was letterboxed (may be a crop)
    offset_x: int = 0  # crop origin inside the full image
    offset_y: int = 0
    full_size: tuple[int, int] | None = None  # (w, h) of the uploaded image


@dataclass
class Detection:
    bbox: list[int]  # [x, y, w, h] in original image pixels
    score: float


@dataclass
class Prediction:
    verdict: str
    confidence: float
    score: float
    detections: list[Detection] = field(default_factory=list)
    image_size: tuple[int, int] = (0, 0)
    inference_ms: float = 0.0
    anomaly_map: np.ndarray | None = None  # (S, S) in letterbox space


def load_image(source) -> Image.Image:
    """Open from a path or file-like object, honouring EXIF orientation."""
    image = Image.open(source)
    image = ImageOps.exif_transpose(image)
    return image.convert("RGB")


def letterbox(image: Image.Image, size: int) -> tuple[Image.Image, Letterbox]:
    w, h = image.size
    scale = size / max(w, h)
    new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
    resized = image.resize((new_w, new_h), Image.BILINEAR)
    canvas = Image.new("RGB", (size, size), PAD_COLOR)
    pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
    canvas.paste(resized, (pad_x, pad_y))
    return canvas, Letterbox(scale, pad_x, pad_y, (w, h))


def piece_mask(boxed: Image.Image) -> np.ndarray | None:
    """Rough segmentation of the machete (dark handle + bright, unsaturated blade).

    The inspection table has rust stains that look "anomalous" too; scoring only
    inside the piece stops the background from dominating the image score. In
    the production cabin (uniform background) this becomes almost trivial.
    """
    hsv = np.asarray(boxed.convert("HSV"), dtype=np.float32)
    sat, val = hsv[..., 1], hsv[..., 2]

    # 1) handle: biggest dark region
    dark = ndimage.binary_opening(val < 70, iterations=2)
    labels, n = ndimage.label(dark)
    if n == 0:
        return None
    sizes = ndimage.sum(dark, labels, range(1, n + 1))
    if sizes.max() < 0.01 * dark.size:
        return None
    handle = ndimage.binary_fill_holes(ndimage.binary_closing(labels == (int(sizes.argmax()) + 1), iterations=6))

    # 2) blade: bright, unsaturated metal that touches the handle
    bright = ndimage.binary_opening((val > 170) & (sat < 35), iterations=2)
    blabels, bn = ndimage.label(bright)
    near = ndimage.binary_dilation(handle, iterations=8)
    touching = np.unique(blabels[near & bright])
    blade = np.isin(blabels, touching[touching > 0])

    mask = ndimage.binary_closing(handle | blade, iterations=4)
    return ndimage.binary_dilation(mask, iterations=6)


def prepare(image: Image.Image, size: int, use_mask: bool) -> tuple[Image.Image, Letterbox, np.ndarray | None]:
    """Locate the piece, crop it (region of interest) and letterbox the crop.

    The piece covers a small part of a phone photo, so a 1-2 mm defect would
    be only a couple of feature patches; cropping first makes it ~3x larger.
    In the cabin the V-cradle gives this crop for free (fixed position).
    """
    if not use_mask:
        boxed, lb = letterbox(image, size)
        return boxed, lb, None
    small, slb = letterbox(image, size)
    rough = piece_mask(small)
    if rough is None:
        boxed, lb = letterbox(image, size)
        return boxed, lb, None
    w, h = image.size
    ys, xs = np.nonzero(rough)
    margin = 0.03 * max(w, h)
    x0 = max(0, int((xs.min() - slb.pad_x) / slb.scale - margin))
    y0 = max(0, int((ys.min() - slb.pad_y) / slb.scale - margin))
    x1 = min(w, int((xs.max() + 1 - slb.pad_x) / slb.scale + margin))
    y1 = min(h, int((ys.max() + 1 - slb.pad_y) / slb.scale + margin))
    boxed, lb = letterbox(image.crop((x0, y0, x1, y1)), size)
    lb.offset_x, lb.offset_y, lb.full_size = x0, y0, (w, h)
    return boxed, lb, piece_mask(boxed)


def to_input(image: Image.Image) -> np.ndarray:
    arr = np.asarray(image, dtype=np.float32)[None].transpose(0, 3, 1, 2) / 255.0
    return ((arr - IMAGENET_MEAN) / IMAGENET_STD).astype(np.float32)


class FeatureExtractor:
    """ResNet-18 layer2+layer3 patch descriptors (C=384, stride 8) via ONNX Runtime."""

    def __init__(self, backbone: Path = BACKBONE) -> None:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.getenv("ORT_THREADS", "4"))
        self.session = ort.InferenceSession(str(backbone), opts, providers=["CPUExecutionProvider"])

    def __call__(self, x: np.ndarray) -> np.ndarray:
        f2, f3 = self.session.run(None, {"image": x})  # (1,128,H/8,W/8), (1,256,H/16,W/16)
        h, w = f2.shape[-2:]
        f3 = ndimage.zoom(f3, (1, 1, h / f3.shape[-2], w / f3.shape[-1]), order=1)
        feats = np.concatenate([f2, f3], axis=1)
        return ndimage.uniform_filter(feats, size=(1, 1, 3, 3), mode="nearest")  # local neighbourhood


def nearest_distance(patches: np.ndarray, bank: np.ndarray, bank_sq: np.ndarray) -> np.ndarray:
    """Euclidean distance from each patch to its nearest memory-bank entry."""
    d2 = (patches**2).sum(1, keepdims=True) - 2.0 * patches @ bank.T + bank_sq[None, :]
    return np.sqrt(np.maximum(d2.min(axis=1), 0.0))


def greedy_coreset(features: np.ndarray, n: int, seed: int = 0) -> np.ndarray:
    """k-center greedy subsampling on a random projection (PatchCore, sec. 3.2)."""
    if n >= len(features):
        return features
    rng = np.random.default_rng(seed)
    z = features @ (rng.standard_normal((features.shape[1], 128)).astype(np.float32) / math.sqrt(128))
    idx = [int(rng.integers(len(z)))]
    dist = np.linalg.norm(z - z[idx[0]], axis=1)
    for _ in range(n - 1):
        i = int(dist.argmax())
        idx.append(i)
        dist = np.minimum(dist, np.linalg.norm(z - z[i], axis=1))
    return features[idx]


class PatchCore:
    def __init__(self, memory_bank: np.ndarray, meta: dict, extractor: FeatureExtractor | None = None):
        self.memory_bank = memory_bank.astype(np.float32)
        self._bank_sq = (self.memory_bank**2).sum(1)
        self.meta = meta
        self.image_size = int(meta["image_size"])
        self.threshold = float(meta["threshold"])
        self.score_scale = float(meta.get("score_scale", 1.0))
        self.pixel_threshold = float(meta.get("pixel_threshold", self.threshold))
        self.min_box_area = float(meta.get("min_box_area_ratio", 0.002))
        self.use_mask = bool(meta.get("piece_mask", False))
        self.extractor = extractor or FeatureExtractor()

    # ---------------------------------------------------------------- training
    @classmethod
    def fit(
        cls,
        images: list[Image.Image],
        image_size: int = 384,
        coreset_size: int = 8000,
        seed: int = 0,
        use_mask: bool = False,
    ):
        extractor = FeatureExtractor()
        feats = []
        for image in images:
            boxed, _, _ = prepare(image, image_size, use_mask)
            f = extractor(to_input(boxed))  # 1,C,h,w
            feats.append(f[0].reshape(f.shape[1], -1).T)  # hw,C
        bank = greedy_coreset(np.concatenate(feats), coreset_size, seed=seed)
        meta = {"image_size": image_size, "threshold": 0.0, "coreset_size": len(bank), "piece_mask": use_mask}
        return cls(bank, meta, extractor)

    # --------------------------------------------------------------- inference
    def anomaly_map(self, image: Image.Image) -> tuple[np.ndarray, Letterbox]:
        boxed, lb, mask = prepare(image, self.image_size, self.use_mask)
        f = self.extractor(to_input(boxed))
        _, c, h, w = f.shape
        dist = nearest_distance(f[0].reshape(c, -1).T, self.memory_bank, self._bank_sq).reshape(h, w)
        full = ndimage.gaussian_filter(ndimage.zoom(dist, (self.image_size / h, self.image_size / w), order=1), sigma=4)
        if mask is not None:
            full = np.where(mask, full, 0.0)
        return full, lb

    def score(self, image: Image.Image) -> float:
        amap, _ = self.anomaly_map(image)
        return float(amap.max())

    def predict(self, image: Image.Image, max_boxes: int = 5) -> Prediction:
        t0 = time.perf_counter()
        amap, lb = self.anomaly_map(image)
        score = float(amap.max())
        is_defect = score > self.threshold
        detections = self._boxes(amap, lb, max_boxes) if is_defect else []
        return Prediction(
            verdict="DEFECTO" if is_defect else "OK",
            confidence=round(self._squash(abs(score - self.threshold)), 4),
            score=round(score, 4),
            detections=detections,
            image_size=lb.full_size or lb.original_size,
            inference_ms=round((time.perf_counter() - t0) * 1000, 1),
            anomaly_map=amap,
        )

    def _squash(self, distance: float) -> float:
        """Distance from the threshold -> 0.5..1: how sure we are either way."""
        return 1.0 / (1.0 + math.exp(-distance / max(self.score_scale, 1e-6)))

    def _boxes(self, amap: np.ndarray, lb: Letterbox, max_boxes: int) -> list[Detection]:
        labels, n = ndimage.label(amap > self.pixel_threshold)
        if n == 0:  # image above threshold but no region above pixel threshold: box the peak area
            labels, n = ndimage.label(amap > amap.max() * 0.9)
        min_area = self.min_box_area * amap.size
        boxes = []
        for i, sl in enumerate(ndimage.find_objects(labels), start=1):
            if sl is None:
                continue
            region = labels[sl] == i
            if region.sum() < min_area:
                continue
            peak = float(amap[sl][region].max())
            boxes.append((peak, self._to_original(sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, lb)))
        if not boxes:  # every region was tiny: in mode b a DEFECTO always carries a box, use the peak region
            peak_label = labels[np.unravel_index(int(amap.argmax()), amap.shape)]
            sl = ndimage.find_objects((labels == peak_label).astype(int))[0] if peak_label else None
            if sl is None:
                y, x = np.unravel_index(int(amap.argmax()), amap.shape)
                sl = (slice(max(0, y - 8), y + 8), slice(max(0, x - 8), x + 8))
            boxes.append((float(amap.max()), self._to_original(sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, lb)))
        boxes.sort(key=lambda b: b[0], reverse=True)
        return [
            Detection(bbox=bbox, score=round(self._squash(peak - self.threshold), 4))
            for peak, bbox in boxes[:max_boxes]
        ]

    @staticmethod
    def _to_original(x0: int, y0: int, x1: int, y1: int, lb: Letterbox) -> list[int]:
        cw, ch = lb.original_size  # letterboxed (crop) space -> crop pixels -> full-image pixels
        fw, fh = lb.full_size or lb.original_size
        ox0 = max(0, min(cw, round((x0 - lb.pad_x) / lb.scale))) + lb.offset_x
        oy0 = max(0, min(ch, round((y0 - lb.pad_y) / lb.scale))) + lb.offset_y
        ox1 = max(0, min(cw, round((x1 - lb.pad_x) / lb.scale))) + lb.offset_x
        oy1 = max(0, min(ch, round((y1 - lb.pad_y) / lb.scale))) + lb.offset_y
        ox0, ox1 = min(ox0, fw), min(ox1, fw)
        oy0, oy1 = min(oy0, fh), min(oy1, fh)
        return [ox0, oy0, max(1, ox1 - ox0), max(1, oy1 - oy0)]

    # -------------------------------------------------------------- persistence
    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "memory_bank.npy", self.memory_bank.astype(np.float16))
        (directory / "model_card.json").write_text(
            json.dumps(self.meta, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    @classmethod
    def load(cls, directory: Path, extractor: FeatureExtractor | None = None) -> PatchCore:
        meta = json.loads((directory / "model_card.json").read_text(encoding="utf-8"))
        bank = np.load(directory / "memory_bank.npy")
        return cls(bank, meta, extractor)
