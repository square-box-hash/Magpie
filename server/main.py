import os, sqlite3, threading, time
from contextlib import closing, asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel
import yt_dlp

BASE = Path(__file__).resolve().parent
DB = BASE / "library.db"
MUSIC = BASE / "music"
# Optional: set COOKIES_BROWSER=firefox in PowerShell to get past YouTube bot checks
COOKIES_BROWSER = os.getenv("COOKIES_BROWSER")

# Status flow: queued -> inbox | failed
def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("""CREATE TABLE IF NOT EXISTS songs(
        id INTEGER PRIMARY KEY, url TEXT UNIQUE, title TEXT, tags TEXT,
        status TEXT DEFAULT 'queued', path TEXT, saved_at REAL)""")
    return c

class Harvest(BaseModel):
    url: str
    title: str | None = None
    tags: list[str] = []

def download(url: str):
    MUSIC.mkdir(exist_ok=True)
    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(MUSIC / "%(title).150B [%(id)s].%(ext)s"),
        "noplaylist": True,
        "windowsfilenames": True,
        "quiet": True,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}],
    }
    if COOKIES_BROWSER:
        opts["cookiesfrombrowser"] = (COOKIES_BROWSER,)
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=True)
            path = str(Path(info["requested_downloads"][0]["filepath"]).resolve())
        with closing(db()) as con, con:
            con.execute("UPDATE songs SET status='inbox', path=?, title=? WHERE url=?",
                        (path, info.get("title"), url))
    except Exception as e:
        print("download failed:", url, e)
        with closing(db()) as con, con:
            con.execute("UPDATE songs SET status='failed' WHERE url=?", (url,))

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Re-queue anything left 'queued' by a restart
    with closing(db()) as con:
        stale = [r[0] for r in con.execute("SELECT url FROM songs WHERE status='queued'")]
    if stale:
        threading.Thread(target=lambda: [download(u) for u in stale], daemon=True).start()
    yield

app = FastAPI(lifespan=lifespan)

@app.post("/harvest")
def harvest(item: Harvest, bg: BackgroundTasks):
    with closing(db()) as con, con:
        row = con.execute("SELECT status FROM songs WHERE url=?", (item.url,)).fetchone()
        if row is None:
            con.execute("INSERT INTO songs(url,title,tags,saved_at) VALUES(?,?,?,?)",
                        (item.url, item.title, ",".join(item.tags), time.time()))
            queue = True
        elif row[0] == "failed":      # re-saving a failed song retries it
            con.execute("UPDATE songs SET status='queued' WHERE url=?", (item.url,))
            queue = True
        else:
            queue = False
    if queue:
        bg.add_task(download, item.url)
    return {"ok": True, "duplicate": not queue}

@app.get("/inbox")
def inbox():
    with closing(db()) as con:
        rows = con.execute("SELECT id,title,tags,path FROM songs WHERE status='inbox'").fetchall()
    return [dict(zip(("id", "title", "tags", "path"), r)) for r in rows]
