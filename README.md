# 🎙️ ClearWave — AI Background Noise Remover

A **free, local, AI-powered** background noise remover that runs entirely on your machine.  
No internet required after setup. No usage limits. No data sent anywhere.

---

## ✅ Features

- 🧠 **AI Spectral Noise Reduction** — STFT-based spectral subtraction + Wiener filtering
- 🎵 **Multi-format support** — WAV, MP3, OGG, FLAC, M4A, AAC, WMA
- 🔒 **100% Private** — everything stays on your computer
- ⚡ **Fast** — processes most files in seconds
- 🎛️ **Adjustable strength** — Light / Balanced / Aggressive / Max presets
- 🌊 **Waveform preview** — visualize your audio before processing

---

## 🚀 Quick Start

### Requirements
- **Python 3.8+** — https://python.org
- **ffmpeg** (optional, for non-WAV formats) — https://ffmpeg.org

### Windows
```
Double-click: start_windows.bat
```

### Mac / Linux
```bash
chmod +x start_mac_linux.sh
./start_mac_linux.sh
```

### Manual
```bash
pip install -r requirements.txt
python app.py
# Then open http://localhost:5000
```

---

## 🔧 How It Works

1. **Noise Estimation** — Identifies the quietest 15% of audio frames as the noise profile
2. **Spectral Subtraction** — Removes the estimated noise from every frequency bin
3. **Wiener Filter** — Smooths results across time to eliminate "musical noise" artifacts
4. **Reconstruction** — Overlap-add synthesis rebuilds clean audio

**Strength settings:**
| Preset | Value | Best For |
|--------|-------|----------|
| Light  | 35%   | Subtle hiss, light hum |
| Balanced | 75% | General use (recommended) |
| Aggressive | 88% | Loud background noise |
| Max | 98% | Heavy noise (may affect voice) |

---

## 📁 File Structure

```
noise-remover/
├── app.py              # Flask backend + AI noise algorithm
├── templates/
│   └── index.html      # Web UI
├── requirements.txt    # Python dependencies
├── start_windows.bat   # Windows launcher
├── start_mac_linux.sh  # Mac/Linux launcher
├── uploads/            # Temp folder (auto-created)
└── outputs/            # Processed files (auto-created)
```

---

## 💡 Tips

- **WAV files** work without ffmpeg and process fastest
- For **voice recordings**, use "Balanced" (75%)
- For **music with noise**, use "Light" (35%) to preserve quality
- Output files are saved in the `outputs/` folder as well as downloaded

---

Made with ❤️ using Python, Flask, NumPy & SciPy
