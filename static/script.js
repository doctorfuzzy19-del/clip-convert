const urlInput = document.getElementById('youtube-url');
const fetchBtn = document.getElementById('fetch-btn');
const videoInfoDiv = document.getElementById('video-info');
const thumbnailImg = document.getElementById('thumbnail');
const titleEl = document.getElementById('video-title');
const qualitySelect = document.getElementById('quality-select');
const downloadBtn = document.getElementById('download-btn');
const statusDiv = document.getElementById('status');

let currentUrl = '';

function showStatus(msg, isError = false) {
    statusDiv.textContent = msg;
    statusDiv.classList.remove('hidden');
    statusDiv.style.color = isError ? '#ff6b6b' : '#feca57';
}

function hideStatus() {
    statusDiv.classList.add('hidden');
}

fetchBtn.addEventListener('click', async () => {
    const url = urlInput.value.trim();
    if (!url) {
        showStatus('Please paste a YouTube link.', true);
        return;
    }

    hideStatus();
    fetchBtn.disabled = true;
    fetchBtn.textContent = 'Loading...';

    try {
        const res = await fetch('/api/info', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.error || 'Failed to fetch video info.');
        }

        currentUrl = url;

        thumbnailImg.src = data.thumbnail || '';
        titleEl.textContent = data.title || 'Unknown title';

        qualitySelect.innerHTML = '';
        data.formats.forEach((f) => {
            const opt = document.createElement('option');
            opt.value = f.value;
            opt.textContent = f.label;
            qualitySelect.appendChild(opt);
        });

        videoInfoDiv.classList.remove('hidden');
        showStatus('Video info loaded. Choose a quality and download.');
    } catch (err) {
        showStatus(err.message, true);
    } finally {
        fetchBtn.disabled = false;
        fetchBtn.textContent = 'Get Info';
    }
});

downloadBtn.addEventListener('click', async () => {
    if (!currentUrl || !qualitySelect.value) return;

    hideStatus();
    downloadBtn.disabled = true;
    downloadBtn.textContent = 'Downloading...';
    showStatus('Downloading on the server – this can take a minute for long videos...');

    try {
        const res = await fetch('/api/download', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                url: currentUrl,
                quality: qualitySelect.value,
            }),
        });

        if (!res.ok) {
            const errData = await res.json();
            throw new Error(errData.error || 'Download failed.');
        }

        const filename = decodeURIComponent(res.headers.get('X-Filename') || 'clip_convert_video.mp4');

        // Convert the response to a blob and trigger a download
        const blob = await res.blob();
        const downloadUrl = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(downloadUrl);

        showStatus('✅ Download started! Check your browser downloads.');
    } catch (err) {
        showStatus(err.message, true);
    } finally {
        downloadBtn.disabled = false;
        downloadBtn.textContent = '⬇️ Download';
    }
});
