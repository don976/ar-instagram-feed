"""Reads the studio's latest Instagram posts (read only) and writes a small public feed for the website:
OUT/posts.json, one 560x700 picture per post and OUT/checked.json (the time of the last good run). Runs on GitHub (see .github/workflows/update-feed.yml) or by hand.

Needs two environment values, never written to any file or log here:
  META_ACCESS_TOKEN    a Meta key that may read the Instagram account (instagram_basic)
  META_IG_ACCOUNT_ID   the Instagram business account's number
Optional: OUT (folder, default "docs"), COUNT (default 6).

Fails (exit 1) and leaves the old feed in place if Meta does not answer or fewer than 4 posts have a usable picture.
No captions, names or comments are read or published: only each post's link, kind, date and picture."""
import io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from PIL import Image

API = "https://graph.facebook.com/v25.0"
W, H = 560, 700                                  # the page shows the pictures 4:5
OUT = os.environ.get("OUT", "docs"); COUNT = int(os.environ.get("COUNT", "6"))
TOKEN = os.environ.get("META_ACCESS_TOKEN", "").strip(); IG = os.environ.get("META_IG_ACCOUNT_ID", "").strip()
if not TOKEN or not IG: sys.exit("META_ACCESS_TOKEN and META_IG_ACCOUNT_ID must be set")
if not re.fullmatch(r"[0-9]+", IG): sys.exit("META_IG_ACCOUNT_ID must be a number")

def graph(path, fields, **more):
    """One read from Meta. The key travels in a header, never in the address, so it cannot end up in a log."""
    url = "%s/%s?%s" % (API, path, urllib.parse.urlencode(dict(fields=fields, **more)))
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            try: msg = json.load(e).get("error", {}); msg = "%s (code %s)" % (msg.get("message"), msg.get("code"))
            except Exception: msg = "no details"
            if e.code < 500 or attempt == 2: sys.exit("Meta answered HTTP %s: %s" % (e.code, msg.replace(TOKEN, "***")))
        except Exception as e:
            if attempt == 2: sys.exit("Meta did not answer: " + type(e).__name__)
        time.sleep(5 * (attempt + 1))

def picture(url):
    """Downloads one picture and returns it cut to 4:5 from the middle at 560x700, or None if it is not a picture."""
    if not url or not url.startswith("https://"): return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "feed-fetch"}), timeout=40) as r: raw = r.read(12_000_000)
        im = Image.open(io.BytesIO(raw)); im.load(); im = im.convert("RGB")
    except Exception: return None
    w, h = im.size
    if w < 300 or h < 300: return None
    if w * H > h * W: nw = h * W // H; im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))        # too wide: trim the sides
    else: nh = w * H // W; top = (h - nh) // 2; im = im.crop((0, top, w, top + nh))                    # too tall: trim top and bottom
    return im.resize((W, H), Image.LANCZOS)

def code(link):
    m = re.fullmatch(r"https://www\.instagram\.com/(?:[A-Za-z0-9_.]+/)?(p|reel|tv)/([A-Za-z0-9_-]{5,40})/?", link or "")
    return m.group(2) if m else None

media = graph(IG + "/media", "id,media_type,media_product_type,media_url,thumbnail_url,permalink,timestamp", limit="20").get("data", [])
posts, files = [], {}
for m in media:
    if len(posts) >= COUNT: break
    sc = code(m.get("permalink"))
    if not sc: continue
    kind = "reel" if m.get("media_type") == "VIDEO" else "album" if m.get("media_type") == "CAROUSEL_ALBUM" else "photo"
    im = picture(m.get("thumbnail_url")) or (None if kind == "reel" else picture(m.get("media_url")))
    if im is None and kind == "album":            # an album that opens on a video: use its first slide with a picture
        for c in graph(m["id"] + "/children", "media_type,media_url,thumbnail_url").get("data", []):
            im = picture(c.get("thumbnail_url")) or (None if c.get("media_type") == "VIDEO" else picture(c.get("media_url")))
            if im is not None: break
    if im is None: print("skipped a post with no usable picture"); continue
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=82, optimize=True, progressive=True)
    name = "p-%s.jpg" % sc; files[name] = buf.getvalue()
    posts.append({"link": "https://www.instagram.com/%s/%s/" % ("reel" if kind == "reel" else "p", sc), "img": name, "kind": kind, "when": (m.get("timestamp") or "")[:19]})
if len(posts) < min(4, COUNT): sys.exit("only %d posts with a usable picture: the old feed stays" % len(posts))

os.makedirs(OUT, exist_ok=True)
old = None
try: old = json.load(open(os.path.join(OUT, "posts.json")))
except Exception: pass
same = bool(old) and old.get("posts") == posts and all(os.path.exists(os.path.join(OUT, n)) for n in files)
if not same:
    for n, b in files.items(): open(os.path.join(OUT, n), "wb").write(b)
    for n in os.listdir(OUT):
        if re.fullmatch(r"p-[A-Za-z0-9_-]+\.jpg", n) and n not in files: os.remove(os.path.join(OUT, n))
    json.dump({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "posts": posts}, open(os.path.join(OUT, "posts.json"), "w"), indent=1)
# every good run leaves its time here (published, but kept out of the repository's history): a stale time means the job has stopped
json.dump({"checked": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(os.path.join(OUT, "checked.json"), "w"))
print("%d posts, newest %s, %s" % (len(posts), posts[0]["when"], "no change" if same else "feed updated"))
