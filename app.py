import os
import uuid
import shutil
import traceback
import subprocess
import numpy as np
from flask import Flask, request, jsonify, send_file, render_template
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'wav', 'mp3', 'ogg', 'flac', 'm4a', 'aac', 'wma'}

# ── helpers ───────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def ffmpeg_available():
    """Cross-platform check — shutil.which avoids WinError 2."""
    return shutil.which('ffmpeg') is not None

def run_ffmpeg(*args):
    """Run ffmpeg safely; raises RuntimeError on failure."""
    cmd = ['ffmpeg'] + list(args)
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors='replace'))

def read_wav_stdlib(path):
    """
    Pure-stdlib WAV reader (no scipy needed).
    Returns (sample_rate:int, data:np.ndarray[int16]).
    Supports 8-bit, 16-bit, 24-bit, 32-bit PCM, mono & stereo.
    """
    import wave
    with wave.open(path, 'rb') as wf:
        nc      = wf.getnchannels()
        sw      = wf.getsampwidth()   # bytes per sample per channel
        rate    = wf.getframerate()
        nframes = wf.getnframes()
        raw     = wf.readframes(nframes)

    if sw == 1:
        arr  = np.frombuffer(raw, dtype=np.uint8)
        data = ((arr.astype(np.int16) - 128) * 256)
    elif sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).copy()
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        s = (b[:,2].astype(np.int32) << 16 |
             b[:,1].astype(np.int32) << 8  |
             b[:,0].astype(np.int32))
        s[s >= 0x800000] -= 0x1000000
        data = (s >> 8).astype(np.int16)
    elif sw == 4:
        s    = np.frombuffer(raw, dtype=np.int32).copy()
        data = (s >> 16).astype(np.int16)
    else:
        raise RuntimeError(f"Unsupported WAV sample width: {sw*8}-bit")

    if nc > 1:
        data = data.reshape(-1, nc)
    return rate, data

# ── noise reduction ───────────────────────────────────────────────────────────

def spectral_noise_reduction(audio, sr, strength=0.75):
    """
    STFT spectral subtraction + Gaussian time-smoothing.
    Input/output: 1-D float32 numpy array, range [-1, 1].
    """
    from scipy.fft import rfft, irfft
    from scipy.ndimage import gaussian_filter1d

    n_fft = 2048
    hop   = n_fft // 4
    win   = np.hanning(n_fft)
    pad   = n_fft

    padded = np.concatenate([np.zeros(pad), audio.astype(np.float64), np.zeros(pad)])

    frames = []
    for i in range(0, len(padded) - n_fft, hop):
        frames.append(rfft(padded[i:i+n_fft] * win))
    if not frames:
        return audio.copy()

    spec  = np.array(frames)
    mag   = np.abs(spec)
    phase = np.angle(spec)

    # noise profile: median of quietest 15 % of frames
    energy  = mag.mean(axis=1)
    thresh  = np.percentile(energy, 15)
    noise_f = mag[energy <= thresh]
    if len(noise_f) == 0:
        noise_f = mag[:max(1, len(mag)//10)]
    noise   = np.median(noise_f, axis=0) + 1e-10

    alpha     = 1.0 + strength * 2.5
    beta      = 0.01
    clean_mag = np.maximum(mag - alpha * noise[np.newaxis, :], beta * mag)

    sigma = 1.5 + strength
    for b in range(clean_mag.shape[1]):
        clean_mag[:, b] = gaussian_filter1d(clean_mag[:, b], sigma=sigma)

    clean_spec = clean_mag * np.exp(1j * phase)
    out        = np.zeros(len(padded))
    wsum       = np.zeros(len(padded))
    for idx, fr in enumerate(clean_spec):
        i = idx * hop
        out [i:i+n_fft] += irfft(fr, n=n_fft).real * win
        wsum[i:i+n_fft] += win ** 2

    nz = wsum > 1e-8
    out[nz] /= wsum[nz]
    out = out[pad:pad + len(audio)]

    peak = np.abs(out).max()
    if peak > 0.99:
        out *= 0.99 / peak
    return out.astype(np.float32)


def remove_noise(input_path, output_path, strength=0.75):
    """
    Full pipeline:
      1. Convert non-WAV to WAV via ffmpeg (if available)
      2. Read WAV
      3. Spectral noise reduction
      4. Write cleaned WAV (then encode back via ffmpeg if needed)
    """
    import scipy.io.wavfile as wavfile

    ext    = input_path.rsplit('.', 1)[-1].lower()
    is_wav = (ext == 'wav')
    tmp_in = None   # temp WAV created from non-WAV input

    try:
        # ── 1. decode to WAV if needed ────────────────────────────────────────
        if is_wav:
            wav_in = input_path
        else:
            if not ffmpeg_available():
                raise RuntimeError(
                    f"ffmpeg not found on your system.\n"
                    f"To process .{ext} files you need ffmpeg installed:\n"
                    f"  Windows : https://ffmpeg.org/download.html  (add to PATH)\n"
                    f"  Mac     : brew install ffmpeg\n"
                    f"  Linux   : sudo apt install ffmpeg\n\n"
                    f"Alternatively, upload a .WAV file — that works without ffmpeg."
                )
            tmp_in = input_path + '_in.wav'
            run_ffmpeg('-y', '-i', input_path,
                       '-ar', '44100', '-ac', '1', '-sample_fmt', 's16',
                       tmp_in)
            wav_in = tmp_in

        # ── 2. read WAV ────────────────────────────────────────────────────────
        try:
            rate, data = wavfile.read(wav_in)
        except Exception:
            rate, data = read_wav_stdlib(wav_in)

        mono = (data.ndim == 1)
        if mono:
            data = data[:, np.newaxis]
        orig_dtype = data.dtype

        # normalise → float32
        if orig_dtype == np.int16:
            af = data.astype(np.float32) / 32768.0
        elif orig_dtype == np.int32:
            af = data.astype(np.float32) / 2_147_483_648.0
        elif orig_dtype == np.uint8:
            af = (data.astype(np.float32) - 128.0) / 128.0
        else:
            af = data.astype(np.float32)

        # ── 3. noise reduction per channel ───────────────────────────────────
        cleaned = np.stack(
            [spectral_noise_reduction(af[:, ch], rate, strength)
             for ch in range(af.shape[1])],
            axis=1
        )
        if mono:
            cleaned = cleaned[:, 0]

        # back to int16 for output (universal compatibility)
        out_data = np.clip(cleaned * 32768.0, -32768, 32767).astype(np.int16)

        # ── 4. write output ───────────────────────────────────────────────────
        out_ext = output_path.rsplit('.', 1)[-1].lower()

        if out_ext == 'wav':
            wavfile.write(output_path, rate, out_data)
        else:
            # write temp WAV → encode to target format
            tmp_out = output_path + '_out.wav'
            wavfile.write(tmp_out, rate, out_data)
            try:
                run_ffmpeg('-y', '-i', tmp_out, output_path)
            finally:
                if os.path.exists(tmp_out):
                    os.remove(tmp_out)

    finally:
        if tmp_in and os.path.exists(tmp_in):
            os.remove(tmp_in)

    return output_path


# ── Flask routes ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/process', methods=['POST'])
def process():
    if 'audio' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file     = request.files['audio']
    strength = float(request.form.get('strength', 0.75))

    if not file.filename:
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({
            'error': f'Unsupported format. Allowed: {", ".join(sorted(ALLOWED_EXTENSIONS))}'
        }), 400

    filename    = secure_filename(file.filename)
    uid         = str(uuid.uuid4())[:8]
    ext         = filename.rsplit('.', 1)[1].lower()
    input_path  = os.path.join(UPLOAD_FOLDER, f'{uid}_input.{ext}')
    output_path = os.path.join(OUTPUT_FOLDER,  f'{uid}_cleaned.{ext}')

    file.save(input_path)

    try:
        remove_noise(input_path, output_path, strength=strength)
        return jsonify({
            'success':     True,
            'download_id': uid,
            'filename':    f'cleaned_{filename}'
        })
    except Exception as e:
        print(traceback.format_exc())      # full trace in your terminal
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(input_path):
            os.remove(input_path)


@app.route('/download/<uid>')
def download(uid):
    for fname in os.listdir(OUTPUT_FOLDER):
        if fname.startswith(uid):
            path = os.path.join(OUTPUT_FOLDER, fname)
            ext  = fname.rsplit('.', 1)[1]
            return send_file(path, as_attachment=True,
                             download_name=f'cleaned_audio.{ext}')
    return jsonify({'error': 'File not found'}), 404


if __name__ == '__main__':
    print("\n🎙️  ClearWave running at http://localhost:5000\n")
    app.run(debug=True, port=5000)
