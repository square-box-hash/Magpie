# Own Spotify Saver

Save a song you like from any web page in one click, tag it, and decide later whether it goes into a playlist.

Two parts:

- `extension/` — a Manifest V3 Chrome extension. It is only a capture surface: it reads the current tab's URL and title, takes tags, and POSTs to the local server.
- `server/` — a local FastAPI + SQLite server that downloads the audio with yt-dlp and stores the song with a status.

The **Inbox** is the point: saving is instant, and the playlist decision happens later, when you are actually listening.

## Status flow

```
queued  ->  inbox      (download + ffmpeg extraction succeeded)
        ->  failed     (download failed; saving the same URL again retries it)
```

## 1. Server

```powershell
cd own-spotify\server
pip install fastapi uvicorn yt-dlp
winget install ffmpeg
uvicorn main:app --port 8000
```

The database (`library.db`), its WAL files and downloaded audio (`music/`) are created next to `main.py`.

Test it without the extension:

```powershell
curl.exe -X POST http://localhost:8000/harvest -H "Content-Type: application/json" -d "{\"url\":\"https://www.youtube.com/watch?v=XXXX\",\"title\":\"Test\",\"tags\":[\"chill\"]}"
curl.exe http://localhost:8000/inbox
```

If YouTube returns a bot check, point yt-dlp at a browser's cookies:

```powershell
$env:COOKIES_BROWSER = "firefox"
uvicorn main:app --port 8000
```

## 2. Extension

1. Open `chrome://extensions` and turn on **Developer mode**.
2. **Load unpacked** → select the `extension` folder.
3. On a song page press `Alt+S`, add tags, click **Save to inbox**.

If the server is down the save is queued in `chrome.storage.local` and retried every minute by the service worker.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/harvest` | `{url, title, tags}` → insert or retry, starts the download in the background |
| GET | `/inbox` | rows with `status='inbox'`: `id, title, tags, path` |

## Next

- Stage player reading `/inbox` with **Add to playlist / Discard**.
- `POST /inbox/{id}/decide` to move a song into a playlist or delete it.
- Right-click context menu ("Save this link").

## Notes

- Private use on your own devices.
- `ffmpeg` must be on PATH for the audio extraction step.
- Duplicate URLs are skipped unless the previous attempt `failed`.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
