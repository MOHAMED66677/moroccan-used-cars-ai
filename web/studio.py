"""
studio.py — photographs our own 3D taxi (static/models/grand_taxi.glb) for the home page.
Usage: python web/studio.py            -> static/img/studio/*.webp
Five close-ups for the sliding cards, and a line drawing (white on transparent) for "Comment ça marche".
The pictures are ours: nothing is downloaded.
"""
import base64
import io
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static/img/studio"

# name: (camera position, point looked at, field of view) — as fractions of the half-size of the car (x = length, y = height, z = width)
VIEWS = {
    "price": ((2.5, 0.35, 3.4), (0.42, -0.12, 0.0), 28),
    "negotiate": ((2.7, -0.1, 0.9), (0.95, -0.3, 0.42), 17),
    "compare": ((0.9, 0.0, 4.2), (0.58, -0.55, 0.9), 20),
    "budget": ((0.0, 0.1, 8.6), (0.0, 0.12, 0.0), 30),
    "loss": ((-2.6, 0.2, 2.2), (-0.8, -0.12, 0.2), 27),
}

PAGE = """<!doctype html><body style="margin:0"><script type="importmap">{"imports":{"three":"/static/vendor/three/three.module.js"}}</script>
<script type="module">
import * as THREE from "three";
import { GLTFLoader } from "/static/vendor/three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "/static/vendor/three/RoomEnvironment.js";
const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
r.toneMapping = THREE.ACESFilmicToneMapping; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
const car = (await new GLTFLoader().loadAsync("/static/models/grand_taxi.glb")).scene;
let box = new THREE.Box3().setFromObject(car); const size = box.getSize(new THREE.Vector3());
if (size.z > size.x) { const g = new THREE.Group(); car.rotation.y += Math.PI / 2; }
box = new THREE.Box3().setFromObject(car); const c = box.getCenter(new THREE.Vector3()), h = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
const at = (p) => new THREE.Vector3(c.x + p[0] * h.x, c.y + p[1] * h.y, c.z + p[2] * h.z);
const pic = (scene, cam, w, ht) => { r.setPixelRatio(1); r.setSize(w, ht); cam.aspect = w / ht; cam.updateProjectionMatrix(); r.render(scene, cam); return r.domElement.toDataURL("image/png"); };

const studio = new THREE.Scene(); studio.background = new THREE.Color(0x0c0c0e); studio.fog = new THREE.Fog(0x0c0c0e, h.x * 3.5, h.x * 9);
studio.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.03).texture; studio.environmentIntensity = 0.16;
const floor = new THREE.Mesh(new THREE.PlaneGeometry(h.x * 40, h.x * 40), new THREE.MeshStandardMaterial({ color: 0x1b1b1f, roughness: 0.55, metalness: 0.1 }));
floor.rotation.x = -Math.PI / 2; floor.position.y = box.min.y; floor.receiveShadow = true; studio.add(floor);
const key = new THREE.SpotLight(0xfff1dd, 95, 0, 0.6, 0.9, 1.6); key.position.copy(at([1.4, 6, 4])); key.target.position.copy(c); key.castShadow = true; key.shadow.mapSize.set(4096, 4096); key.shadow.bias = -0.0004; key.shadow.radius = 6;
const rim = new THREE.SpotLight(0xcfdcff, 150, 0, 0.7, 1, 1.6); rim.position.copy(at([-1.8, 4, -5])); rim.target.position.copy(c);
studio.add(key, key.target, rim, rim.target, car); car.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
window.photo = (pos, look, fov) => { const cam = new THREE.PerspectiveCamera(fov, 1, 0.05, 500); cam.position.copy(at(pos)); cam.lookAt(at(look)); return pic(studio, cam, 1400, 1120); };

window.lines = (pos, look, fov, w, ht) => {           // technical drawing: visible edges only
  const s = new THREE.Scene();
  car.traverse((o) => { if (!o.isMesh) return; o.updateWorldMatrix(true, false);
    const m = new THREE.Mesh(o.geometry, new THREE.MeshBasicMaterial({ colorWrite: false, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 2 })); m.applyMatrix4(o.matrixWorld); s.add(m);
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 28), new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 1 })); e.applyMatrix4(o.matrixWorld); s.add(e); });
  const cam = new THREE.PerspectiveCamera(fov, 1, 0.05, 500); cam.position.copy(at(pos)); cam.lookAt(at(look)); r.setClearColor(0, 0); return pic(s, cam, w, ht); };
window.ready = true;
</script>"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path != "/studio": return super().do_GET()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE.encode())


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    image = lambda url: Image.open(io.BytesIO(base64.b64decode(url.split(",")[1])))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); g = b.new_page()
        g.on("pageerror", lambda e: print("ERROR", e))
        g.goto(f"http://127.0.0.1:{srv.server_port}/studio"); g.wait_for_function("window.ready")
        for name, (pos, look, fov) in VIEWS.items():
            im = image(g.evaluate("([a, b, c]) => photo(a, b, c)", [pos, look, fov])).convert("RGB")
            im.resize((840, 672), Image.LANCZOS).save(OUT / f"{name}.webp", quality=84, method=6)
        im = image(g.evaluate("() => lines([2.6, 1.3, 5.4], [0, 0, 0], 34, 1900, 1300)"))
        im = im.crop(im.getbbox())
        im.save(OUT / "lines.webp", quality=60, method=6)
        b.close()
    for f in sorted(OUT.glob("*.webp")):
        print(f.name, Image.open(f).size, f.stat().st_size // 1024, "KB")
