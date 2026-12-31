from PIL import Image,ImageOps,UnidentifiedImageError
from io import BytesIO
import hashlib,re
MAX=5*1024*1024
Image.MAX_IMAGE_PIXELS=12_000_000
def encode(raw):
    if not raw or len(raw)>MAX:raise ValueError('Ukuran gambar maksimal 5 MB.')
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format not in ('PNG','JPEG','WEBP') or getattr(im,'n_frames',1)!=1 or im.width*im.height>12_000_000:raise ValueError()
            im=ImageOps.exif_transpose(im);im.thumbnail((1600,1600));im=im.convert('RGBA')
            bg=Image.new('RGB',im.size,'white');bg.paste(im,mask=im.getchannel('A'))
            for quality in (85,75,65,55,45):
                b=BytesIO();bg.save(b,'WEBP',quality=quality,method=4);v=b.getvalue()
                if len(v)<=300_000:return hashlib.sha256(v).hexdigest(),v,bg.size
            bg.thumbnail((1000,1000));b=BytesIO();bg.save(b,'WEBP',quality=50);v=b.getvalue()
            if len(v)>300_000:raise ValueError()
            return hashlib.sha256(v).hexdigest(),v,bg.size
    except (OSError,ValueError,Image.DecompressionBombError,UnidentifiedImageError):raise ValueError('Gambar tidak valid, terlalu besar, atau format tidak didukung.')
def valid_id(v):return isinstance(v,str) and bool(re.fullmatch('[0-9a-f]{64}',v))

def compact_image(raw):
    """Generate a mobile-sized WebP, retaining the original file for projector."""
    with Image.open(BytesIO(raw)) as im:
        im=im.convert('RGB')
        for side in (960,800,640,480,320):
            im.thumbnail((side,side),Image.Resampling.LANCZOS)
            for quality in (80,65,50,40):
                b=BytesIO();im.save(b,'WEBP',quality=quality,method=4)
                if len(b.getvalue())<=100_000:return b.getvalue()
    raise ValueError('Gambar peserta tidak dapat dikompresi.')
