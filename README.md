# 🎬 YTDown — YouTube Video Downloader

A beautiful local YouTube downloader with 1080p support. Downloads videos directly to your machine.

---

## ✅ Requirements

- Python 3.8+
- ffmpeg (required for merging 1080p video+audio)

---

## 🚀 Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Install ffmpeg (if not already installed)

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt install ffmpeg
```

**Windows:**
Download from https://ffmpeg.org/download.html and add to PATH.

### 3. Run the app
```bash
python app.py
```

### 4. Open in browser
```
http://localhost:5000
```

---

## 📁 Project Structure

```
yt-downloader/
├── app.py              ← Flask backend
├── requirements.txt    ← Python dependencies
├── README.md           ← This file
├── downloads/          ← Downloaded videos saved here
└── templates/
    └── index.html      ← Frontend UI
```

---

## ✨ Features

- 🎥 Download up to 1080p (or highest available)
- 🎵 Audio-only MP3 extraction
- 📊 Real-time download progress bar
- 📂 Shows all downloaded files
- 🖥️ Fully local — no data leaves your machine
