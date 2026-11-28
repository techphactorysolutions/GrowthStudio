"""Create original portrait JPEGs locally and optionally host them for Instagram."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, unquote
from urllib.request import Request, urlopen

import engine as e


def pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont
        if not hasattr(ImageFont, "load_default") or int(Image.__version__.split(".")[0]) < 11:
            raise ImportError
        return Image, ImageDraw, ImageFont
    except ImportError:
        raise e.Problem('For photo imports and generated cards, install Pillow 11 or newer. On Windows run py -m pip install "Pillow>=11".') from None


def render(title, body, signature, *, vertical=False):
    Image, Draw, Font = pillow()
    palettes = [
        ("#F2EFDF","#182F2A","#42715D","#C9D9B4"),
        ("#202735","#F8F2E5","#DFAC84","#53546A"),
        ("#F4E4DC","#3C2530","#914554","#DDBFB4")]
    bg, ink, accent, band = palettes[hashlib.sha256(title.encode()).digest()[0] % len(palettes)]
    offset=255 if vertical else 0
    image = Image.new("RGB",(1080,1920 if vertical else 1350),bg)
    draw = Draw.Draw(image)
    draw.rectangle((0,0,1080,28),fill=accent)
    draw.rounded_rectangle((76,119+offset,236,137+offset),radius=9,fill=band)
    def block(text, size, y, height):
        y+=offset
        for point in range(size,21,-2):
            font = Font.load_default(size=point)
            width = 916
            lines, line = [], ""
            for word in text.split():
                prospect = (line + " " + word).strip()
                if draw.textlength(prospect,font=font) > width and line:
                    lines.append(line)
                    line = word
                else:
                    line = prospect
            lines.append(line)
            step = int(point * 1.34)
            if len(lines)*step <= height and all(draw.textlength(q,font=font)<=width for q in lines):
                for q in lines:
                    draw.text((78,y),q,font=font,fill=ink)
                    y += step
                return
        raise e.Problem("The generated text did not fit the image. Autopilot will try another draft.")
    block(title,92,211,400)
    draw.line((78,654+offset,1002,654+offset),fill=band,width=3)
    block(body,57,718,412)
    if signature:
        block(signature,32,1200,96)
    stream = io.BytesIO()
    image.save(stream,format="JPEG",quality=90,optimize=True)
    return stream.getvalue()


def require_video():
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:
        raise e.Problem("Install FFmpeg with H.264 support and reopen the studio, or select photo cards.")
    return ffmpeg


def reel(title,body,signature):
    ffmpeg=require_video()
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        (root/"opening.jpg").write_bytes(render(title,"",signature,vertical=True))
        (root/"answer.jpg").write_bytes(render(title,body,signature,vertical=True))
        command=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-filter_complex_threads","1",
            "-loop","1","-framerate","24","-t","2.7","-i","opening.jpg",
            "-loop","1","-framerate","24","-t","5.6","-i","answer.jpg",
            "-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-filter_complex",
            "[0:v][1:v]xfade=transition=fade:duration=0.5:offset=2.2,scale=out_range=tv,format=yuv420p[v]",
            "-map","[v]","-map","2:a","-t","7.8","-c:v","libx264","-threads","2",
            "-color_range","tv","-preset","veryfast","-crf","22","-c:a","aac","-b:a","96k","-movflags","+faststart","post.mp4"]
        try:
            subprocess.run(command,cwd=root,check=True,capture_output=True,timeout=180)
            return (root/"post.mp4").read_bytes()
        except (OSError,subprocess.SubprocessError):
            raise e.Problem("Reel encoding failed. Check FFmpeg has libx264 and AAC support, or choose photo cards.") from None


def credentials(value):
    parts=urlsplit(value)
    if (parts.scheme!="cloudinary" or not parts.username or not parts.password or
        not re.fullmatch(r"[a-z0-9_-]+",parts.hostname or "") or parts.port or parts.path not in ("","/")):
        raise e.Problem("Use the Cloudinary environment URL from the API Keys page.")
    return parts.hostname, unquote(parts.username), unquote(parts.password)


def cloud_url():
    f=e.DATA/"image-host.txt"
    return f.read_text(encoding="utf8").strip() if f.exists() else os.getenv("CLOUDINARY_URL","").strip()


def save_host(value):
    value=e.clean(value,1000,"the Cloudinary environment URL",True)
    credentials(value)
    e.private_file("image-host.txt",value)


def host_media(image,kind):
    video=kind=="Reel"
    mime="video/mp4" if video else "image/jpeg"
    route="video" if video else "image"
    cloud,key,secret=credentials(cloud_url())
    public_id="growth_studio/"+hashlib.sha256(image).hexdigest()[:32]
    fields={"overwrite":"true","public_id":public_id,"timestamp":str(int(time.time()))}
    signed="&".join(k+"="+fields[k] for k in sorted(fields))
    fields.update(api_key=key,signature=hashlib.sha256((signed+secret).encode()).hexdigest())
    boundary=uuid.uuid4().hex
    text_fields="".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k,v in fields.items())
    ext="mp4" if video else "jpg"
    file_header=f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="post.{ext}"\r\nContent-Type: {mime}\r\n\r\n'
    body=b"".join([(text_fields+file_header).encode(),image,f"\r\n--{boundary}--\r\n".encode()])
    req=Request(f"https://api.cloudinary.com/v1_1/{cloud}/{route}/upload",
                data=body,headers={"Content-Type":f"multipart/form-data; boundary={boundary}"})
    try:
        with urlopen(req,timeout=120) as response:
            url=json.load(response)["secure_url"]
        if not isinstance(url,str) or not url.startswith("https://"):
            raise ValueError
        return url
    except (OSError,HTTPError,URLError,ValueError,KeyError,TypeError):
        raise e.Problem("Media hosting failed. Check the Cloudinary key, quota and network connection.") from None
