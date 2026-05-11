import curl_cffi
import urllib.parse
import subprocess
import os
import json
import requests
import re
from pathlib import Path

OUTPUT_DIR = "D:/Videos"
Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
os.chdir(OUTPUT_DIR)

headers = {
    "Origin": "https://player.videasy.net",
    "Referer": "https://player.videasy.net",
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Mobile Safari/537.36",
}

def get_decrypted_sources(title, mediaType, tmdbId, seasonId=1, episodeId=1):
    response = requests.get(
        "http://localhost:8000/sources",
        params={
            "title": title,
            "mediaType": mediaType,
            "tmdbId": tmdbId,
            "seasonId": seasonId,
            "episodeId": episodeId
        }
    )
    return response.json()

def get_m3u8_content(video_url):
    r = curl_cffi.get(video_url, http_version="v2", headers=headers, timeout=30)
    if r.status_code != 200:
        raise Exception(f"Failed to fetch m3u8: {r.status_code}")
    return r.text

def parse_ts(m3u8_content, base_url):
    lines = m3u8_content.splitlines()
    ts_segments = []
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#"):
            if line.startswith("http"):
                ts_segments.append(line)
            else:
                ts_segments.append(urllib.parse.urljoin(base_url, line))
    return ts_segments

def download_all_ts(ts_list, output_ts_file="video.ts"):
    print(f"Downloading {len(ts_list)} segments...")
    
    with open(output_ts_file, "wb") as outfile:
        for i, url in enumerate(ts_list):
            print(f"[{i+1}/{len(ts_list)}] Downloading segment...", end=" ")
            
            for attempt in range(3):
                try:
                    r = curl_cffi.get(url, http_version="v2", headers=headers, timeout=30)
                    if r.status_code == 200:
                        outfile.write(r.content)
                        print("✓")
                        break
                except Exception as e:
                    if attempt == 2:
                        print(f"✗ Failed: {str(e)[:50]}")
                    else:
                        print(f"retry {attempt+1}...", end=" ")
    
    print(f"\nAll segments saved to {output_ts_file}")
    return output_ts_file

def convert_vtt_to_srt(vtt_file, srt_file):
    try:
        with open(vtt_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        content = re.sub(r'^WEBVTT.*?\n\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'(\d{2}:\d{2}:\d{2})\.(\d{3})', r'\1,\2', content)
        
        with open(srt_file, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return True
    except Exception as e:
        print(f"Could not convert VTT to SRT: {e}")
        return False

def download_subtitle(subtitle_url, output_file="subtitles.vtt"):
    if not subtitle_url:
        return None
    
    print(f"Downloading English subtitles...")
    r = curl_cffi.get(subtitle_url, http_version="v2", headers=headers, timeout=30)
    
    if r.status_code == 200:
        with open(output_file, "wb") as f:
            f.write(r.content)
        print(f"✅ Subtitles saved to {output_file}")
        
        srt_file = output_file.replace('.vtt', '.srt')
        if convert_vtt_to_srt(output_file, srt_file):
            print(f"✅ Converted to SRT: {srt_file}")
            return srt_file
        
        return output_file
    
    return None

def convert_ts_to_mp4(ts_file, mp4_file=None, subtitle_file=None):
    """Convertit le fichier TS en MP4 avec ffmpeg"""
    if mp4_file is None:
        mp4_file = ts_file.replace('.ts', '.mp4')
    
    print(f"🔄 Converting TS to MP4...")
    
    cmd = ["ffmpeg", "-i", ts_file, "-c", "copy", "-bsf:a", "aac_adtstoasc", mp4_file]
    
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        print(f"Conversion failed: {result.stderr}")
        return None
    
    print(f"Successfully converted to {mp4_file}")
    
    if subtitle_file and os.path.exists(subtitle_file):
        print(f"Adding English subtitles...")
        
        mp4_with_subs = mp4_file.replace('.mp4', '_with_subs.mp4')
        
        cmd_subs = [
            "ffmpeg", "-i", mp4_file,
            "-i", subtitle_file,
            "-c", "copy",
            "-c:s", "mov_text",
            "-metadata:s:s:0", "language=eng",
            "-metadata:s:s:0", "title=English",
            mp4_with_subs
        ]
        
        print(f"Running: {' '.join(cmd_subs)}")
        result_subs = subprocess.run(cmd_subs, capture_output=True, text=True)
        
        if result_subs.returncode == 0:
            os.remove(mp4_file)
            os.rename(mp4_with_subs, mp4_file)
            print(f"English subtitles added to {mp4_file}")
        else:
            print(f"⚠️ Could not add subtitles: {result_subs.stderr}")
    
    size = os.path.getsize(mp4_file) / (1024 * 1024)
    print(f"File size: {size:.2f} MB")
    
    return mp4_file

def cleanup_temp_files(*files):
    for file in files:
        if file and os.path.exists(file):
            try:
                os.remove(file)
                print(f"🧹 Removed temp file: {file}")
            except:
                pass

def download_to_mp4(title, mediaType, tmdbId, seasonId=1, episodeId=1, keep_ts=False):
    print(f"\n{'='*60}")
    print(f"Downloading: {title} (TMDB: {tmdbId})")
    print(f"{'='*60}\n")
    
    print("Fetching decrypted sources...")
    result = get_decrypted_sources(title, mediaType, tmdbId, seasonId, episodeId)
    
    if not result.get("data"):
        print("No data in response")
        return None
    
    sources = result.get("data", {}).get("sources", [])
    if not sources:
        print("No sources found")
        return None
    
    video_url = sources[0].get("url")
    
    subtitles = result.get("data", {}).get("subtitles", [])
    english_subs = [s for s in subtitles if s.get("lang") == "English"]
    
    if english_subs:
        english_sub = english_subs[-1] 
        subtitle_url = english_sub.get("url")
        print(f"Found {len(english_subs)} English subtitle(s), using the last one")
    else:
        subtitle_url = None
        print("No English subtitle found")
    
    if not video_url:
        print("No video URL found")
        return None
    
    print(f"🎥 Video URL found")
    if subtitle_url:
        print(f"English subtitle found")
    
    print("\nFetching playlist...")
    try:
        m3u8_content = get_m3u8_content(video_url)
    except Exception as e:
        print(f"Failed to fetch m3u8: {e}")
        return None
    
    base_url = "/".join(video_url.split("/")[:-1]) + "/"
    ts_segments = parse_ts(m3u8_content, base_url)
    print(f"Found {len(ts_segments)} TS segments")
    
    subtitle_file = None
    if subtitle_url:
        subtitle_file = download_subtitle(subtitle_url, f"{title}_English_subtitles.vtt")
    
    ts_filename = f"{title}_S{seasonId:02d}E{episodeId:02d}.ts"
    download_all_ts(ts_segments, ts_filename)
    
    mp4_filename = f"{title}_S{seasonId:02d}E{episodeId:02d}.mp4"
    final_mp4 = convert_ts_to_mp4(ts_filename, mp4_filename, subtitle_file)
    
    if not keep_ts and final_mp4:
        cleanup_temp_files(ts_filename)
    
    if subtitle_file and os.path.exists(subtitle_file):
        cleanup_temp_files(subtitle_file)
    
    vtt_file = subtitle_file.replace('.srt', '.vtt') if subtitle_file else None
    if vtt_file and os.path.exists(vtt_file):
        cleanup_temp_files(vtt_file)
    
    return final_mp4

if __name__ == "__main__":
    mp4_file = download_to_mp4(
        title="the-super-mario-galaxy-movie",
        mediaType="movie",
        tmdbId="1226863",
        seasonId=1,
        episodeId=1,
        keep_ts=False  
    )
    
    if mp4_file:
        print(f"\nSuccess! Video saved to: {mp4_file}")
        print(f"The video includes English subtitles")
        print(f"In VLC: Subtitles -> Subtitle Track -> English")