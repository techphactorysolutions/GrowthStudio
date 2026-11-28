"""Import original files into the local media bank."""
import hashlib
import math
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import cards
import engine as e

MAX_BYTES = 64 * 1024 * 1024
storage_lock = threading.Lock()


def photo(source, target):
    Image, _, _ = cards.pillow()
    from PIL import ImageOps
    with source.open("rb") as f:
        brand = f.read(32)
    heif = brand[4:8] == b"ftyp" and any(b in brand for b in (b"heic",b"mif1",b"heix",b"hevc"))
    if heif:
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener(thumbnails=False)
        except ImportError:
            tool = shutil.which("heif-convert")
            if not tool:
                raise e.Problem("For HEIC photos run Install-Card-Support.cmd again, or export a JPEG.") from None
            decoded = source.with_suffix(".jpg")
            try:
                subprocess.run([tool,str(source),str(decoded)],capture_output=True,check=True,timeout=60)
            except (OSError,subprocess.SubprocessError):
                raise e.Problem("Could not decode this HEIC. Export it as a JPEG and try again.") from None
            source = decoded
    try:
        with Image.open(source,formats=("JPEG","PNG","WEBP","HEIF") if heif else ("JPEG","PNG","WEBP")) as original:
            if original.width*original.height > 90_000_000:
                raise e.Problem("Resize this photo to 90 megapixels or less before importing.")
            original.draft("RGB",(2160,2700))
            im = ImageOps.exif_transpose(original).convert("RGBA")
            im.thumbnail((1080,1350),Image.Resampling.LANCZOS)
            w,h = im.size
            # Fit the whole frame. Pad when a very tall or wide original would otherwise be cropped.
            canvas_w=max(w,math.ceil(h*0.8))
            canvas_h=max(h,math.ceil(w/1.91))
            canvas = Image.new("RGB",(canvas_w,canvas_h),"#171917")
            canvas.paste(im,((canvas_w-w)//2,(canvas_h-h)//2),im.getchannel("A"))
            canvas.save(target,"JPEG",quality=92,optimize=True)
    except (OSError, ValueError, KeyError, Image.DecompressionBombError):
        raise e.Problem("The photo could not be opened. Choose a JPEG, PNG, WebP or supported HEIC.") from None


def video(source,target):
    with source.open("rb") as f:
        header=f.read(16)
    if header[4:8] not in (b"ftyp",b"moov",b"mdat",b"wide",b"free"):
        raise e.Problem("Choose an MP4 or QuickTime MOV video.")
    command=[cards.require_video(),"-nostdin","-hide_banner","-loglevel","error","-protocol_whitelist","file",
        "-f","mov","-i",str(source),"-map","0:v:0","-map","0:a:0?","-sn","-dn","-map_metadata","-1",
        "-map_chapters","-1","-vf","scale=w='min(1080,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,fps=30,format=yuv420p",
        "-c:v","libx264","-threads","2","-preset","veryfast","-crf","22","-c:a","aac","-b:a","128k",
        "-movflags","+faststart",str(target)]
    try:
        subprocess.run(command,check=True,capture_output=True,timeout=240)
    except (OSError,subprocess.SubprocessError):
        raise e.Problem("FFmpeg could not prepare this clip. Try a shorter MP4 or MOV with a video track.") from None
    if target.stat().st_size>MAX_BYTES:
        raise e.Problem("The prepared clip exceeds 64 MiB. Choose a shorter clip or add its hosted URL.")


def receive(stream,size,kind,brief):
    if not 0<size<=MAX_BYTES:
        raise e.Problem("Choose a file up to 64 MiB, or use a direct HTTPS link.")
    if kind not in ("Photo","Reel"):
        raise e.Problem("Choose Photo or Reel.")
    brief=e.clean(brief,1200,"what the media shows",True)
    with tempfile.TemporaryDirectory(dir=e.DATA) as folder:
        source=Path(folder)/"original"
        remaining=size
        digest=hashlib.sha256()
        with source.open("wb") as f:
            while remaining:
                chunk=stream.read(min(1024*1024,remaining))
                if not chunk:
                    raise e.Problem("The import was interrupted. Choose the file again.")
                digest.update(chunk)
                f.write(chunk)
                remaining-=len(chunk)
        key="local:"+digest.hexdigest()
        with e.database() as db:
            if db.execute("SELECT 1 FROM pilot_assets WHERE url=?",(key,)).fetchone():
                raise e.Problem("This file is already in the media bank or has been used.")
        ext=".mp4" if kind=="Reel" else ".jpg"
        target=Path(folder)/("ready"+ext)
        (video if kind=="Reel" else photo)(source,target)
        name=digest.hexdigest()+ext
        with storage_lock, e.database() as db:
            db.execute("BEGIN IMMEDIATE")
            added=db.execute("INSERT OR IGNORE INTO pilot_assets(kind,url,brief,local_file) VALUES (?,?,?,?)",
                             (kind,key,brief,name))
            if not added.rowcount:
                raise e.Problem("This file is already in the media bank or has been used.")
            dest=e.DATA/"cards"
            dest.mkdir(exist_ok=True)
            target.replace(dest/name)
    return name


def remove(pid):
    with storage_lock,e.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT local_file FROM pilot_assets WHERE id=? AND used=0",(pid,)).fetchone()
        if not row:
            raise e.Problem("This media has already been used or removed.")
        db.execute("DELETE FROM pilot_assets WHERE id=?",(pid,))
        name=row["local_file"]
        if name and not db.execute("SELECT 1 FROM pilot_posts WHERE card=?",(name,)).fetchone():
            db.commit()
            (e.DATA/"cards"/name).unlink(missing_ok=True)
