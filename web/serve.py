#!/usr/bin/env python3
"""Start the player:  python3 serve.py   then open http://localhost:8000"""
import functools, http.server, os, sys, webbrowser

http.server.SimpleHTTPRequestHandler.extensions_map.update(
    {".js": "text/javascript", ".mjs": "text/javascript", ".glb": "model/gltf-binary", ".webp": "image/webp"})
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.path.dirname(os.path.abspath(__file__)))
server = http.server.ThreadingHTTPServer(("0.0.0.0", port), handler)
print(f"Open http://localhost:{port}")
if "--no-browser" not in sys.argv:
    webbrowser.open(f"http://localhost:{port}")
server.serve_forever()
