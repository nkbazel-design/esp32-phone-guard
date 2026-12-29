"""Phone guard.   python -X utf8 guard.py   then http://127.0.0.1:8447
ESP32-CAM picture -> YOLOX finds the phone -> one catch is counted -> the C3 waves the sign and speaks. Everything stays on this laptop."""
import collections, csv, json, re, struct, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import cv2, numpy as np, serial
from serial.tools import list_ports
HERE = Path(__file__).resolve().parent; DATA = HERE / "data"; SOUND = HERE / "sound"
SURE, STAY, NEED, LAST, GONE = .6, .35, 3, 5, 5.0    # .6 in 3 of the last 5 pictures = in the hand, .35 keeps it; away for 5 s = put down
# tested with one phone on one desk: raise SURE if it catches other things, lower it if it misses your phone
port = lambda f: next((p.device for p in list_ports.comports() if f(p)), None)
state = dict(on=False, alert=True, held=False, count=0, score=0, fps=0, cam="...", arm="...", test=0, since=None, longest=0)
frame = [b"", 0]; jobs = collections.deque(maxlen=6); servo = dict(goal=-99, lo=10, hi=170, speed=4)

class Rule:
    """Turns single scores into catches, so one wrong picture is never counted."""
    def __init__(s): s.last = collections.deque(maxlen=LAST); s.held = False; s.seen = 0
    def feed(s, score, t):
        s.last.append(score >= SURE)
        if score >= (STAY if s.held else SURE): s.seen = t
        if not s.held and sum(s.last) >= NEED: s.held = True; return "up"
        if s.held and t - s.seen > GONE: s.held = False; s.last.clear(); return "down"

def pictures():
    while True:
        try:
            name = port(lambda p: p.vid == 0x1A86)
            if not name: raise OSError("الكاميرا مش موصولة")
            c = serial.Serial(); c.port, c.baudrate, c.timeout, c.write_timeout = name, 921600, .1, 1; c.dtr = c.rts = False; c.open()
            with c:
                try: c.set_buffer_size(rx_size=262144)
                except Exception: pass
                time.sleep(2); c.write(b"R"); b, quiet = b"", time.time()
                while time.time() - quiet < 6:
                    b = (b + c.read(8192))[-200000:]; m = None
                    for m in re.finditer(rb"\xff\xd8\xff.*?\xff\xd9", b, re.S): pass
                    if not m: continue
                    b, d = b[m.end():], m[0]; i = cv2.imdecode(np.frombuffer(d, np.uint8), 1)
                    if i is not None and i.shape[:2] == (240, 320): quiet = time.time(); state["cam"] = "ok"; yield i
                raise OSError("الكاميرا ما بتبعت صور")
        except (OSError, serial.SerialException) as e: state["cam"] = str(e)[:60]; time.sleep(1.5)

def look():
    import phone
    rule, times, n = Rule(), collections.deque(maxlen=10), 0
    for img in pictures():
        t = time.time(); found = phone.find(img, low=.05); score = found[0][0] if found else 0
        times.append(t); state["fps"] = round((len(times) - 1) / max(times[-1] - times[0], .01), 1); state["score"] = round(score, 2)
        if state["test"]:                                   # the 60 s test keeps its pictures for checking
            d = DATA / "test"; cv2.imencode(".jpg", img)[1].tofile(str(d / f"{n:04d}_{score:.2f}.jpg")); n += 1
            if t > state["test"]: state["test"] = 0
        else: n = 0
        if state["on"]:
            e = rule.feed(score, t)
            if e == "up": state["count"] += 1; state["since"] = t; jobs.append(state["count"]) if state["alert"] else None; note("up", t)
            if e == "down": state["longest"] = max(state["longest"], round(rule.seen - state["since"])); note("down", rule.seen); jobs.append(0)
        elif rule.held or rule.last: rule = Rule(); jobs.append(0)
        state["held"] = rule.held
        v = cv2.resize(img, (960, 720), interpolation=cv2.INTER_CUBIC)
        if score >= (STAY if rule.held else SURE):
            x, y, w, h = (int(a * 3) for a in found[0][1:]); cv2.rectangle(v, (x, y), (x + w, y + h), (0, 212, 255), 5)
            cv2.putText(v, f"PHONE {score:.0%}", (x, max(y - 14, 30)), cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 212, 255), 2)
        frame[0], frame[1] = cv2.imencode(".jpg", v)[1].tobytes(), frame[1] + 1

def note(what, t):
    DATA.mkdir(exist_ok=True); f = DATA / "catches.csv"; new = not f.exists()
    with f.open("a", encoding="utf8", newline="") as h:
        w = csv.writer(h); new and w.writerow(["time", "event", "count", "alert"]); w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), what, state["count"], int(state["alert"])])

def arm():
    c = None
    while True:
        try:
            if c is None:
                name = port(lambda p: p.vid == 0x303A)
                if not name: raise OSError("الـ C3 مش موصولة")
                c = serial.Serial(name, 115200, timeout=2, write_timeout=2); time.sleep(1); c.reset_input_buffer(); ask(c); state["arm"] = "ok"
            if not jobs: time.sleep(.05); c.in_waiting; continue
            n = jobs.popleft()
            if isinstance(n, str): c.write(n.encode() + b"\n"); c.readline(); ask(c); continue
            if n == -1: send(c, BEEP); continue
            if isinstance(n, Path): say(c, n); continue
            c.write(b"D\n" if n == 0 else b"U\n"); c.readline(); ask(c)       # sign down / sign up, only between the two saved limits
            if n == 0: continue
            clips = sorted(SOUND.glob("*.wav"))
            if clips:                      # calm to angry; with the last line it gives up and closes the sign, then starts again
                k = (n - 1) % len(clips); say(c, clips[k])
                if k == len(clips) - 1: c.write(b"D\n"); c.readline(); ask(c)
        except (OSError, serial.SerialException) as e:
            state["arm"] = str(e)[:60]
            if c: c.close()
            c = None; time.sleep(1.5)
def ask(c):
    c.write(b"?\n"); servo.update({k: int(v) for k, v in re.findall(r"(goal|lo|hi|speed)=(-?\d+)", c.readline().decode(errors="ignore"))})
_t = np.arange(8000) / 16000              # speaker test: three low, soft-edged notes
BEEP = np.concatenate([np.sin(2 * np.pi * f * _t) * np.minimum(1, np.minimum(_t, .5 - _t) * 40) * 12000 for f in (330, 440, 550)]).astype("<i2").tobytes()
def say(c, f):                             # sound/01.wav, 02.wav ... 16 kHz, 16 bit, mono
    with wave.open(str(f)) as w: assert (w.getframerate(), w.getsampwidth(), w.getnchannels()) == (16000, 2, 1), f; x = w.readframes(w.getnframes())
    send(c, x)
def send(c, x):
    c.write(b"A %d\n" % len(x))
    for i in range(0, len(x), 1024):
        c.write(x[i:i + 1024])
        if c.read(1) != b"k": raise OSError("الصوت انقطع")
    c.read_until(b"DONE"); c.readline()

class Web(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, body, kind="application/json", code=200):
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Cache-Control", "no-store"); s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body)
    def do_GET(s):
        if s.headers.get("Host") not in ("127.0.0.1:8447", "localhost:8447"): return s.out(b"", code=403)
        u = s.path.split("?")[0]
        if u == "/": s.out((HERE / "guard.html").read_bytes(), "text/html; charset=utf-8")
        elif u == "/arm": s.out((HERE / "arm.html").read_bytes(), "text/html; charset=utf-8")
        elif u == "/servo": s.out(json.dumps(servo | {"arm": state["arm"]}).encode())
        elif u == "/state": s.out(json.dumps(state | {"n": frame[1], "left": max(0, round(state["test"] - time.time()))}).encode())
        elif u == "/frame.jpg": s.out(frame[0], "image/jpeg")
        else: s.out(b"", code=404)
    def do_POST(s):
        if s.headers.get("X-Reel") != "9": return s.out(b"", code=403)      # only our own page
        if s.path == "/on": state["on"] = not state["on"]
        elif s.path == "/alert": state["alert"] = not state["alert"]
        elif m := re.fullmatch(r"/try/([1-9])", s.path): jobs.append(int(m[1]))      # the same as a real catch, without counting
        elif s.path == "/beep": jobs.append(-1)
        elif m := re.fullmatch(r"/say/([1-9])", s.path): jobs.extend(sorted(SOUND.glob("*.wav"))[int(m[1]) - 1:int(m[1])])
        elif m := re.fullmatch(r"/cmd/(G -?\d{1,3}|L -?\d{1,3} -?\d{1,3}|V \d{1,2}|U|D)", s.path.replace("_", " ")): jobs.append(m[1])
        elif s.path == "/zero": state.update(count=0, longest=0)
        elif s.path == "/test":
            d = DATA / "test"; d.mkdir(parents=True, exist_ok=True); [f.unlink() for f in d.glob("[0-9]*_*.jpg")]; state["test"] = time.time() + 60
        s.out(b"{}")

if __name__ == "__main__":
    for f in (look, arm): threading.Thread(target=f, daemon=True).start()
    print("http://127.0.0.1:8447", flush=True); ThreadingHTTPServer(("127.0.0.1", 8447), Web).serve_forever()
