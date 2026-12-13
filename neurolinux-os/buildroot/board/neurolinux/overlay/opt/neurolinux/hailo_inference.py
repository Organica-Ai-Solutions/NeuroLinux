"""
NeuroLinux — Hailo NPU inference adapter (AI HAT+ 13/26 TOPS)
=============================================================
Wraps HailoRT so vision_service.py and model_inference.py can prefer the
NPU when the Raspberry Pi AI HAT+ is attached and fall through to
CPU/torch/ultralytics when it isn't.

Presence gates:
    1. hailo_platform Python bindings importable
    2. At least one device visible to HailoRT (/dev/hailo0)
    3. A compiled .hef model present in HAILO_MODELS_DIR

If any gate fails the module stays inert — is_available() returns False
and the calling service falls back to its existing CPU path.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("neurolinux.hailo")

HAILO_MODELS_DIR = Path(os.environ.get("HAILO_MODELS_DIR", "/opt/neurolinux/models/hef"))
HAILO_DEVICE_NODE = os.environ.get("HAILO_DEVICE", "/dev/hailo0")

_HAILO_RT: Any = None
_HAILO_IMPORT_ERROR: Optional[str] = None
try:
    import hailo_platform as _hp  # type: ignore
    _HAILO_RT = _hp
except Exception as exc:
    _HAILO_IMPORT_ERROR = f"{type(exc).__name__}: {exc}"


def is_available() -> bool:
    """Cheap boot-time check: bindings importable AND device node exists."""
    return _HAILO_RT is not None and Path(HAILO_DEVICE_NODE).exists()


def device_info() -> Dict[str, Any]:
    """Structured status for /health endpoints. Never raises."""
    info: Dict[str, Any] = {
        "bindings_loaded": _HAILO_RT is not None,
        "device_node": HAILO_DEVICE_NODE,
        "device_present": Path(HAILO_DEVICE_NODE).exists(),
        "models_dir": str(HAILO_MODELS_DIR),
    }
    if _HAILO_IMPORT_ERROR:
        info["import_error"] = _HAILO_IMPORT_ERROR
    if HAILO_MODELS_DIR.exists():
        info["hef_files"] = sorted(p.name for p in HAILO_MODELS_DIR.glob("*.hef"))
    else:
        info["hef_files"] = []
    if is_available():
        try:
            devs = _HAILO_RT.Device.scan()
            info["devices_scanned"] = len(devs)
        except Exception as exc:
            info["scan_error"] = str(exc)
    return info


def find_hef(name_hint: str = "yolov8n") -> Optional[Path]:
    """Locate a .hef by name hint (case-insensitive, substring match)."""
    if not HAILO_MODELS_DIR.exists():
        return None
    lower = name_hint.lower()
    for hef in sorted(HAILO_MODELS_DIR.glob("*.hef")):
        if lower in hef.stem.lower():
            return hef
    heffiles = list(HAILO_MODELS_DIR.glob("*.hef"))
    return heffiles[0] if heffiles else None


class HailoDetector:
    """
    YOLO-compatible detector backed by a HailoRT VDevice.

    Callable interface mirrors ultralytics.YOLO(frame) closely enough for
    vision_service.detect_objects() to drop in with minimal changes:

        det = HailoDetector.load("yolov8n")
        if det:
            results = det.infer(frame)   # -> [{"bbox":[x1,y1,x2,y2],
                                         #     "confidence":float,
                                         #     "class_id":int,
                                         #     "class_name":str}]
    """

    _lock = threading.Lock()

    def __init__(self, hef_path: Path, class_names: Optional[Dict[int, str]] = None):
        if _HAILO_RT is None:
            raise RuntimeError("HailoRT bindings not available")
        self.hef_path = hef_path
        self.class_names = class_names or {}
        self._vdevice = _HAILO_RT.VDevice()
        self._hef = _HAILO_RT.HEF(str(hef_path))
        cfg_params = _HAILO_RT.ConfigureParams.create_from_hef(
            hef=self._hef, interface=_HAILO_RT.HailoStreamInterface.PCIe
        )
        network_groups = self._vdevice.configure(self._hef, cfg_params)
        self._network_group = network_groups[0]
        self._input_vstream_info = self._hef.get_input_vstream_infos()[0]
        self._output_vstream_infos = self._hef.get_output_vstream_infos()
        h, w, _ = self._input_vstream_info.shape
        self.input_hw: Tuple[int, int] = (h, w)
        logger.info(
            "Hailo detector ready: hef=%s input=%dx%d outputs=%d",
            hef_path.name, w, h, len(self._output_vstream_infos),
        )

    @classmethod
    def load(cls, name_hint: str = "yolov8n",
             class_names: Optional[Dict[int, str]] = None) -> Optional["HailoDetector"]:
        """Factory — returns None if unavailable rather than raising."""
        if not is_available():
            return None
        hef = find_hef(name_hint)
        if hef is None:
            logger.warning("Hailo device present but no .hef in %s", HAILO_MODELS_DIR)
            return None
        try:
            return cls(hef, class_names=class_names)
        except Exception as exc:
            logger.warning("Hailo detector init failed (%s) — falling back to CPU", exc)
            return None

    def infer(self, frame_bgr: Any, conf_threshold: float = 0.35) -> List[Dict[str, Any]]:
        """Run one image through the NPU. Returns detection dicts."""
        try:
            import numpy as np
        except ImportError:
            return []
        h_in, w_in = self.input_hw
        try:
            # Resize + BGR->RGB. YOLO on Hailo expects HWC uint8 by default.
            frame = frame_bgr
            if hasattr(frame, "shape") and frame.shape[:2] != (h_in, w_in):
                try:
                    import cv2
                    frame = cv2.resize(frame_bgr, (w_in, h_in))
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                except ImportError:
                    frame = frame_bgr
            arr = np.ascontiguousarray(frame, dtype=np.uint8)[None, ...]

            with self._lock, self._network_group.activate():
                in_params = _HAILO_RT.InputVStreamParams.make(self._network_group)
                out_params = _HAILO_RT.OutputVStreamParams.make(self._network_group)
                with _HAILO_RT.InferVStreams(self._network_group,
                                             in_params, out_params) as pipeline:
                    outputs = pipeline.infer({self._input_vstream_info.name: arr})
        except Exception as exc:
            logger.warning("Hailo infer failed: %s", exc)
            return []
        return self._decode_yolo(outputs, conf_threshold)

    def _decode_yolo(self, outputs: Dict[str, Any],
                     conf_threshold: float) -> List[Dict[str, Any]]:
        """
        Decode raw HEF outputs to detection dicts.

        The exact layout depends on how the .hef was compiled. Hailo's
        Model Zoo yolov8n.hef ships with NMS baked in and returns a
        (num_classes, max_dets, 5) tensor [y1,x1,y2,x2,conf] per class.
        We handle that layout; anything else falls through as empty and
        the caller stays on CPU YOLO.
        """
        detections: List[Dict[str, Any]] = []
        try:
            import numpy as np
        except ImportError:
            return detections
        for _out_name, tensor in outputs.items():
            arr = np.asarray(tensor)
            if arr.ndim == 4 and arr.shape[-1] == 5:
                arr = arr[0]
            if arr.ndim != 3 or arr.shape[-1] != 5:
                continue
            h_in, w_in = self.input_hw
            for class_id in range(arr.shape[0]):
                for det in arr[class_id]:
                    y1, x1, y2, x2, conf = float(det[0]), float(det[1]), \
                                            float(det[2]), float(det[3]), float(det[4])
                    if conf < conf_threshold:
                        continue
                    detections.append({
                        "bbox": [int(x1 * w_in), int(y1 * h_in),
                                 int(x2 * w_in), int(y2 * h_in)],
                        "confidence": conf,
                        "class_id": class_id,
                        "class_name": self.class_names.get(class_id, f"class_{class_id}"),
                    })
        return detections

    def close(self):
        try:
            if getattr(self, "_vdevice", None) is not None:
                self._vdevice.release()
        except Exception:
            pass
