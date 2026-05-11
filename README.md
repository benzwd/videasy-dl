# videasy-dl

Videasy Downloader

## Use

Activate env python and install requirement

```bash
pip install requirements.txt
```

Launch uvicorn server

```bash
uvicorn main:app
```

Edit extractor/main.py file

```python
mp4_file = download_to_mp4(
    title="the-super-mario-galaxy-movie",
    mediaType="movie",
    tmdbId="1226863",
    seasonId=1,
    episodeId=1,
    keep_ts=False
)
```

And launch script

```bash
python main.py
```

## Credits

https://github.com/walterwhite-69/Videasy.net-Decryptor

https://github.com/truelockmc/videasy-dl
