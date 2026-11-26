#!/usr/bin/env python3
"""Three-folder, MP3-only Aperture Science soundboard."""
import argparse
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Aperture Science Soundboard</title>
<style>
:root{color-scheme:dark;--bg:#111315;--panel:#202326;--line:#363b40;--orange:#ff9b42;--muted:#a9afb6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#f5f5f5;font:16px system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;background:#17191b;border-bottom:1px solid var(--line);padding:14px 14px 12px}
.inner,main{max-width:1000px;margin:auto}h1{font-size:24px;margin:0;color:var(--orange);letter-spacing:-.7px}small{color:var(--muted);font-size:12px;letter-spacing:1.2px}
.tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:12px}.tabs button{font-size:13px;padding:5px;overflow-wrap:anywhere}.tabs button[aria-pressed=true]{color:#111315;background:var(--orange);border-color:var(--orange);font-weight:750}.controls{display:flex;gap:8px;margin-top:12px}button,input{font:inherit;border-radius:9px;border:1px solid var(--line);color:inherit;background:var(--panel);touch-action:manipulation}
input{padding:12px;min-width:0;flex:1;font-size:16px}button{cursor:pointer;min-height:46px}button:focus-visible,input:focus-visible{outline:2px solid var(--orange);outline-offset:2px}
#stop{background:#a7282c;border-color:#e06060;font-weight:800;padding:0 18px;color:white}#favFilter{padding:0 12px}#favFilter[aria-pressed=true]{color:var(--orange);border-color:var(--orange)}
#status{margin:10px 0 0;color:var(--muted);font-size:13px;overflow-wrap:anywhere;min-height:19px}main{padding:12px 12px 36px}#count{color:var(--muted);font-size:13px;margin:2px 0 12px}
#board{display:grid;grid-template-columns:repeat(auto-fill,minmax(245px,1fr));gap:8px}.clip{display:flex;min-width:0;border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:hidden}.play{flex:1;display:flex;align-items:center;text-align:left;gap:9px;border:0;border-radius:0;min-width:0;padding:12px 10px;min-height:66px;overflow-wrap:anywhere;font-size:14px}.play .symbol{color:var(--orange);flex:none}.name{min-width:0}.star{width:47px;flex:none;border:0;border-left:1px solid var(--line);border-radius:0;font-size:23px;color:var(--muted)}.star[aria-pressed=true]{color:var(--orange)}.clip.active{border-color:var(--orange)}.clip.active .play{background:#392b21}.play:active,.star:active{background:#454039}
@media(max-width:520px){#board{grid-template-columns:1fr}.play{min-height:57px}}
</style></head><body>
<header><div class="inner"><h1>Aperture // Soundboard</h1><small>APERTURE SCIENCE · VOICE TERMINAL</small>
<nav class="tabs" id="tabs" aria-label="Sound folders"></nav>
<div class="controls"><input type="search" id="search" placeholder="Search clips…" aria-label="Search clips" autocomplete="off"><button id="stop">STOP</button></div>
<div class="controls"><button id="favFilter" aria-pressed="false">☆ Favourites</button><button id="random" style="padding:0 14px">Random</button></div>
<div id="status" role="status">Ready to play</div></div></header>
<main><div id="count"></div><div id="board"></div></main>
<script>
const folders = __FILES__;
const clipLabels = __LABELS__;
const labels = {aperture_ai:"GLaDOS",turret_floor:"Turrets",music:"Music"};
let selected = "aperture_ai";
const audio = new Audio();
const $ = id => document.getElementById(id);
const board = $('board'), status = $('status');
let favourites = new Set(), favOnly = false, current = null, visible = [];
try { favourites = new Set(JSON.parse(localStorage.getItem('glados-favourites') || '[]')); } catch (_) {}
// Migrate v2 favourites stored as filenames to the new folder-qualified IDs.
for(const f of [...favourites]){if(!f.includes('/')){const matches=Object.values(folders).flat().filter(x=>x.split('/').pop()===f);if(matches.length===1){favourites.delete(f);favourites.add(matches[0]);}}}
function saveFavourites(){try{localStorage.setItem('glados-favourites',JSON.stringify([...favourites]));}catch(_){}}
function markActive(){for(const row of board.querySelectorAll('.clip')){const active=row.dataset.file===current;row.classList.toggle('active',active);row.querySelector('.symbol').textContent=active?'■':'▶';}}
function stop(){audio.pause();audio.removeAttribute('src');audio.load();current=null;status.textContent='Ready to play';markActive();}
function basename(file){return file.split('/').pop();}
function clipName(file){return clipLabels[file] || basename(file).replace(/\.mp3$/i,'');}
function play(file, restart=false){
  if(current===file && !restart){stop();return;}
  audio.pause();current=file;audio.src='/audio/'+encodeURIComponent(file);status.textContent='Playing: '+clipName(file);markActive();
  audio.play().catch(err=>{if(current===file && err.name!=='AbortError'){current=null;status.textContent='Could not play: '+file+' — '+err.message;markActive();}});
}
audio.addEventListener('ended',()=>{current=null;status.textContent='Ready to play';markActive();});
function render(){
 const files=folders[selected];
 const terms=$('search').value.toLowerCase().trim().split(/\s+/).filter(Boolean);
 visible=files.filter(f=>(!favOnly||favourites.has(f))&&terms.every(t=>(clipName(f)+' '+basename(f)).toLowerCase().includes(t)));
 $('count').textContent=visible.length+' / '+files.length+' clips';board.replaceChildren();
 if(!visible.length){const msg=document.createElement('p');msg.textContent=files.length?'No matching clips.':'No audio files in this folder.';board.append(msg);return;}
 for(const file of visible){
  const row=document.createElement('div');row.className='clip';row.dataset.file=file;
  const b=document.createElement('button');b.className='play';
  const symbol=document.createElement('span');symbol.className='symbol';symbol.textContent='▶';symbol.setAttribute('aria-hidden','true');
  const name=document.createElement('span');name.className='name';name.textContent=clipName(file);b.title=basename(file);
  b.append(symbol,name);b.onclick=()=>play(file);
  const star=document.createElement('button');star.className='star';
  function updateStar(){const on=favourites.has(file);star.textContent=on?'★':'☆';star.setAttribute('aria-pressed',on);star.setAttribute('aria-label',(on?'Remove favourite: ':'Add favourite: ')+clipName(file));}
  updateStar();star.onclick=()=>{if(favourites.has(file))favourites.delete(file);else favourites.add(file);saveFavourites();if(favOnly)render();else updateStar();};
  row.append(b,star);board.append(row);
 }markActive();
}
$('search').addEventListener('input',render);$('stop').onclick=stop;
$('favFilter').onclick=()=>{favOnly=!favOnly;$('favFilter').setAttribute('aria-pressed',favOnly);render();};
$('random').onclick=()=>{if(visible.length){const candidates=visible.filter(f=>f!==current);play(candidates.length?candidates[Math.floor(Math.random()*candidates.length)]:visible[0],true);}};
for(const key of Object.keys(folders)){const b=document.createElement('button');b.textContent=labels[key];b.title=key;b.dataset.folder=key;b.setAttribute('aria-pressed',key===selected);b.onclick=()=>{selected=key;$('search').value='';favOnly=false;$('favFilter').setAttribute('aria-pressed','false');for(const tab of $('tabs').children)tab.setAttribute('aria-pressed',tab.dataset.folder===selected);render();};$('tabs').append(b);}
render();
</script></body></html>'''


def load_labels(folder, clips):
    """Read editable folder/stem: label lines; also accept bare stems."""
    mapping = {}
    path = folder / 'labels.txt'
    if not path.is_file():
        return mapping
    entries = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition(':')
        if sep and value.strip():
            key = key.strip()
            if key.lower().endswith('.mp3'):
                key = key[:-4]
            entries[key] = value.strip()
    for clip in clips:
        stem = clip[:-4]
        label = entries.get(stem, entries.get(stem.split('/')[-1]))
        if label:
            mapping[clip] = label
    return mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', default=str(Path(__file__).resolve().parent), help='Parent directory containing aperture_ai, turret_floor and music')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--host', default='0.0.0.0', help='Listen address (default: all local interfaces)')
    args = parser.parse_args()
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        parser.error(f'Folder not found: {folder}')
    categories = ('aperture_ai', 'turret_floor', 'music')
    clips = {}
    folders = {key: [] for key in categories}
    for key in categories:
        directory = folder / key
        if not directory.is_dir() or directory.is_symlink():
            print(f'Warning: missing folder {directory}', flush=True)
            continue
        for p in sorted(directory.iterdir(), key=lambda p: p.name.casefold()):
            if not p.is_file() or p.is_symlink() or p.suffix.lower() != '.mp3':
                continue
            clip_id = f'{key}/{p.name}'
            clips[clip_id] = p
            folders[key].append(clip_id)
        print(f'{key}: {len(folders[key])} clips', flush=True)
    if not clips:
        parser.error(f'No audio found in the three subfolders of {folder}')
    clip_labels = load_labels(folder, clips)
    print(f'English labels: {len(clip_labels)} / {len(clips)} clips', flush=True)
    def js_json(data):
        return json.dumps(data, ensure_ascii=True).replace('<', '\\u003c')
    page = re.sub(r'__FILES__|__LABELS__', lambda m: js_json(folders if m[0] == '__FILES__' else clip_labels), PAGE).encode('utf-8')

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.serve(False)

        def do_GET(self):
            self.serve(True)

        def serve(self, body):
            path = urlsplit(self.path).path
            if path == '/':
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(page)))
                self.end_headers()
                if body:
                    self.wfile.write(page)
                return
            clip = clips.get(unquote(path[len('/audio/'):])) if path.startswith('/audio/') else None
            if clip is None:
                self.send_error(404)
                return
            try:
                stream = clip.open('rb')
            except OSError:
                self.send_error(404)
                return
            with stream:
                size = os.fstat(stream.fileno()).st_size
                start, end = 0, size - 1
                range_header = self.headers.get('Range')
                partial = bool(range_header)
                if partial:
                    match = re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})', range_header.strip())
                    valid = bool(match and (match[1] or match[2]) and size)
                    if valid:
                        if match[1]:
                            start = int(match[1]); end = min(int(match[2]), end) if match[2] else end
                        else:
                            start = max(0, size - int(match[2]))
                        valid = start <= end and start < size
                    if not valid:
                        self.send_response(416)
                        self.send_header('Content-Range', f'bytes */{size}')
                        self.send_header('Content-Length', '0')
                        self.end_headers()
                        return
                length = end - start + 1
                self.send_response(206 if partial else 200)
                self.send_header('Content-Type', 'audio/mpeg')
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Length', str(length))
                self.send_header('Cache-Control', 'private, max-age=3600')
                if partial:
                    self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
                self.end_headers()
                if body:
                    stream.seek(start)
                    try:
                        while length:
                            chunk = stream.read(min(length, 65536))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            length -= len(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        pass

    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        print(f'Found {len(clips)} audio files in {folder}', flush=True)
        print(f'Open http://localhost:{args.port} on this computer.', flush=True)
        print(f'On your phone, use http://<computer LAN IP>:{args.port} (same Wi-Fi/LAN).', flush=True)
        print('Press Ctrl+C to stop. Restart to pick up new files or edited labels.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
