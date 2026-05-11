import json
import os
import subprocess
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from typing import Any
from fastapi import FastAPI, HTTPException, Query

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"}

@app.get("/sources")
def get_sources(title: str = Query(...),
  mediaType: str = Query(...),
  tmdbId: str = Query(...),
  provider: str = Query(default="cdn"),
  year: str = Query(default=""),
  episodeId: str = Query(default="1"),
  seasonId: str = Query(default="1"),
  imdbId: str = Query(default="")
  ) -> dict[str, Any]:
    query_params = {
        "title": title,
        "mediaType": mediaType,
        "tmdbId": tmdbId,
        "provider": provider,
        "year": year,
        "episodeId": episodeId,
        "seasonId": seasonId,
        "imdbId": imdbId
    }

    url = f"https://api.videasy.net/{provider}/sources-with-title?{urlencode(query_params)}"

    req = Request(url=url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    })

    data = ""

    try:
      with urlopen(req, timeout=20) as response:
        data = response.read().decode("utf-8", errors="replace").strip()
    except Exception as e:
      print(f"Error fetching sources: {e}")

    if not data:
      raise HTTPException(status_code=404, detail="No sources found or empty ciphertext returned")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    try:
      process = subprocess.Popen(
          ["node", "decrypt.js", tmdbId],  # Note: seul tmdbId en argument
          stdin=subprocess.PIPE,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          cwd=script_dir
      )

      stdout, stderr = process.communicate(input=data, timeout=30)

      if process.returncode != 0:
        print(f"Node stderr: {stderr}")
        raise HTTPException(status_code=500, detail=f"Node decryption failed: {stderr}")
      
      out = json.loads(stdout)
      if not out.get("success"):
        raise HTTPException(status_code=500, detail=f"Decryption logic error: {out.get('error')}")
      return {
        "source": url,
        "provider": provider,
        "data": out["data"]
      }
    except subprocess.TimeoutExpired:
      print("Decryption script timed out")
      raise HTTPException(status_code=504, detail="Decryption timed out")
    except json.JSONDecodeError as e:
      print(f"JSON decode error: {e}")
      raise HTTPException(status_code=500, detail="Invalid JSON output from decryption script")

