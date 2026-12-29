"""Finds a phone (and people) in a picture with the ready-made YOLOX-S model, on this laptop only."""
from pathlib import Path
import hashlib, urllib.request
import cv2, numpy as np, onnxruntime as ort
MODEL = Path(__file__).resolve().parent / "models/yolox_s.onnx"
URL, SHA = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx", "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
if not MODEL.exists():                    # first run only: 36 MB from the official YOLOX release
    print("Downloading the YOLOX-S model (36 MB), first run only...", flush=True); b = urllib.request.urlopen(URL, timeout=60).read()
    if hashlib.sha256(b).hexdigest() != SHA: raise SystemExit("The model file is not the expected one. Try again.")
    MODEL.parent.mkdir(exist_ok=True); MODEL.write_bytes(b)
o = ort.SessionOptions(); o.intra_op_num_threads = 4
net = ort.InferenceSession(str(MODEL), o, providers=["CPUExecutionProvider"]); NAME = net.get_inputs()[0].name; N = net.get_inputs()[0].shape[2]
GRID = np.concatenate([np.stack([*np.meshgrid(np.arange(N // s), np.arange(N // s)), np.full((N // s, N // s), 0)], -1).reshape(-1, 3)[:, :2] for s in (8, 16, 32)])
STEP = np.concatenate([np.full((N // s) ** 2, s) for s in (8, 16, 32)])[:, None]
PERSON, PHONE, REMOTE = 0, 67, 65
def find(img, cls=PHONE, low=.1):
    """[(score, x, y, w, h)] best first, in the picture's own pixels."""
    if img.ndim == 2: img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    k = min(N / img.shape[0], N / img.shape[1]); r = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)
    p = np.full((N, N, 3), 114, np.uint8); p[:r.shape[0], :r.shape[1]] = r
    d = net.run(None, {NAME: p.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    s = d[:, 4] * d[:, 5 + cls]; i = np.where(s > low)[0]
    if not len(i): return []
    c = (d[i, :2] + GRID[i]) * STEP[i]; wh = np.exp(d[i, 2:4]) * STEP[i]; b = np.hstack([c - wh / 2, wh]) / k
    return [(float(s[i[j]]), *map(float, b[j])) for j in np.array(cv2.dnn.NMSBoxes(b.tolist(), s[i].tolist(), low, .45)).ravel()]
