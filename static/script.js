const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const previewArea = document.getElementById('preview-area');
const previewImg = document.getElementById('preview-img');
const clearBtn = document.getElementById('clear-btn');
const convertBtn = document.getElementById('convert-btn');
const modelSelect = document.getElementById('model-select');
const statusEl = document.getElementById('status');
const statusText = document.getElementById('status-text');
const progressBar = document.getElementById('progress-bar');
const progressFill = document.getElementById('progress-fill');
const errorEl = document.getElementById('error');
const resultsEl = document.getElementById('results');
const downloadLink = document.getElementById('download-link');
const pptThumbnail = document.getElementById('ppt-thumbnail');
const shapeCount = document.getElementById('shape-count');
const shapesTbody = document.getElementById('shapes-tbody');
const logEl = document.getElementById('log');

let currentFile = null;
let progressTimer = null;
let progressStart = 0;
const TIMEOUT_SECS = 600;

function log(msg) {
  const ts = new Date().toLocaleTimeString();
  logEl.textContent += `[${ts}] ${msg}\n`;
  logEl.scrollTop = logEl.scrollHeight;
}

function formatTime(secs) {
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return m > 0 ? `${m}m ${s}s` : `${s}s`;
}

function showPreview(file) {
  previewImg.src = URL.createObjectURL(file);
  previewArea.hidden = false;
  dropZone.hidden = true;
  convertBtn.disabled = false;
  hideError();
  resultsEl.hidden = true;
}

function clearImage() {
  currentFile = null;
  previewArea.hidden = true;
  dropZone.hidden = false;
  convertBtn.disabled = true;
  fileInput.value = '';
  hideError();
  hideStatus();
  resultsEl.hidden = true;
  log('Cleared');
}

function showError(msg) {
  errorEl.textContent = msg;
  errorEl.hidden = false;
  log('ERROR: ' + msg);
}

function hideError() { errorEl.hidden = true; }

function showStatus(msg) {
  statusText.textContent = msg;
  statusEl.hidden = false;
}

function startProgress() {
  progressStart = Date.now();
  progressBar.hidden = false;
  progressFill.style.transition = 'none';
  progressFill.style.width = '0%';
  progressFill.textContent = '0%';
  if (progressTimer) clearInterval(progressTimer);
  progressTimer = setInterval(() => {
    const elapsed = (Date.now() - progressStart) / 1000;
    const pct = Math.min(99, (elapsed / TIMEOUT_SECS) * 100);
    progressFill.style.width = pct.toFixed(1) + '%';
    progressFill.textContent = `${Math.round(pct)}% - ${formatTime(elapsed)}`;
  }, 500);
}

function completeProgress() {
  if (progressTimer) { clearInterval(progressTimer); progressTimer = null; }
  progressFill.style.transition = 'width 0.3s ease';
  progressFill.style.width = '100%';
  const elapsed = (Date.now() - progressStart) / 1000;
  progressFill.textContent = `Done in ${formatTime(elapsed)}`;
}

function hideStatus() {
  if (progressTimer) { clearInterval(progressTimer); progressTimer = null; }
  statusEl.hidden = true;
  progressBar.hidden = true;
  progressFill.style.width = '0%';
}

function handleFile(file) {
  log(`File: ${file.name}, ${file.type}, ${(file.size / 1024).toFixed(0)}KB`);
  if (!file.type.match(/^image\/(png|jpeg|gif|webp)$/)) {
    showError('Unsupported file type: ' + file.type);
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    showError('Image too large (max 5MB)');
    return;
  }
  currentFile = file;
  showPreview(file);
  log('Image ready');
}

function renderShapesTable(shapes) {
  shapeCount.textContent = shapes.length;
  shapesTbody.innerHTML = '';
  shapes.forEach((s, i) => {
    const tr = document.createElement('tr');
    const fillHtml = s.fill !== 'none'
      ? `<span class="fill-swatch" style="background:${s.fill}"></span>${s.fill}`
      : '<span style="color:#999">none</span>';
    tr.innerHTML = `
      <td>${i + 1}</td>
      <td>${s.shape_type}</td>
      <td>${s.x}, ${s.y}</td>
      <td>${s.w} x ${s.h}</td>
      <td>${fillHtml}</td>
      <td class="text-cell" title="${(s.text || '').replace(/"/g, '&quot;')}">${s.text || '<span style="color:#999">-</span>'}</td>
    `;
    shapesTbody.appendChild(tr);
  });
}

function renderPptThumbnail(shapes) {
  // Draw a simple thumbnail of the shapes on canvas
  const canvas = pptThumbnail;
  const W = 600, H = 450;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');

  // White background
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, W, H);

  if (shapes.length === 0) return;

  // Find bounds to scale
  let maxX = 0, maxY = 0;
  shapes.forEach(s => {
    maxX = Math.max(maxX, s.x + s.w);
    maxY = Math.max(maxY, s.y + s.h);
  });

  const scaleX = (W - 20) / (maxX || 1);
  const scaleY = (H - 20) / (maxY || 1);
  const scale = Math.min(scaleX, scaleY);
  const offsetX = (W - maxX * scale) / 2;
  const offsetY = (H - maxY * scale) / 2;

  shapes.forEach(s => {
    const x = s.x * scale + offsetX;
    const y = s.y * scale + offsetY;
    const w = s.w * scale;
    const h = s.h * scale;

    ctx.beginPath();

    if (s.shape_type === 'oval') {
      ctx.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, Math.PI * 2);
    } else if (s.shape_type === 'rounded_rectangle' || s.shape_type === 'flowchart_terminator') {
      const r = Math.min(w, h) * 0.2;
      ctx.roundRect(x, y, w, h, r);
    } else if (s.shape_type === 'diamond' || s.shape_type === 'flowchart_decision') {
      ctx.moveTo(x + w / 2, y);
      ctx.lineTo(x + w, y + h / 2);
      ctx.lineTo(x + w / 2, y + h);
      ctx.lineTo(x, y + h / 2);
      ctx.closePath();
    } else if (s.shape_type.includes('arrow')) {
      // Draw as rectangle with arrow hint
      ctx.rect(x, y, w, h);
    } else {
      ctx.rect(x, y, w, h);
    }

    if (s.fill !== 'none') {
      ctx.fillStyle = s.fill;
      ctx.fill();
    }
    ctx.strokeStyle = '#333';
    ctx.lineWidth = 1;
    ctx.stroke();

    // Draw text
    if (s.text) {
      ctx.fillStyle = '#000';
      const fontSize = Math.max(8, Math.min(14, h * 0.25));
      ctx.font = `${fontSize}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      // Truncate long text
      let txt = s.text;
      if (txt.length > 20) txt = txt.slice(0, 18) + '...';
      ctx.fillText(txt, x + w / 2, y + h / 2);
    }
  });
}

// Event listeners
dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => { if (fileInput.files[0]) handleFile(fileInput.files[0]); });

dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
});

document.addEventListener('paste', (e) => {
  const items = e.clipboardData?.items;
  if (!items) return;
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      e.preventDefault();
      const blob = item.getAsFile();
      const ext = blob.type.split('/')[1] || 'png';
      handleFile(new File([blob], `pasted.${ext}`, { type: blob.type }));
      break;
    }
  }
});

clearBtn.addEventListener('click', clearImage);

// Convert with SSE progress
convertBtn.addEventListener('click', async () => {
  if (!currentFile) { showError('No image selected.'); return; }

  hideError();
  resultsEl.hidden = true;
  showStatus('Uploading image...');
  startProgress();
  convertBtn.disabled = true;
  log('Uploading...');

  const formData = new FormData();
  formData.append('model', modelSelect.value);
  formData.append('file', currentFile);

  try {
    const resp = await fetch('/api/convert', { method: 'POST', body: formData });

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      showError(err.detail || `Server error (${resp.status})`);
      return;
    }

    log('Connected, streaming progress...');
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let eventType = null;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split('\n');
      buffer = lines.pop();

      for (const line of lines) {
        if (line.startsWith('event: ')) {
          eventType = line.slice(7).trim();
          log(`SSE event: ${eventType}`);
        } else if (line.startsWith('data: ') && eventType) {
          try {
            const data = JSON.parse(line.slice(6));

            if (eventType === 'progress') {
              showStatus(data.message);
              log(`Step ${data.step}/${data.total}: ${data.message}`);
            } else if (eventType === 'shapes') {
              log(`Extracted ${data.shapes.length} shapes`);
              showStatus(`Found ${data.shapes.length} shapes, building PPT...`);
              renderShapesTable(data.shapes);
              renderPptThumbnail(data.shapes);
            } else if (eventType === 'complete') {
              log(`PPTX: ${data.size} bytes`);
              const bin = atob(data.pptx_base64);
              const bytes = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
              const blob = new Blob([bytes], {
                type: 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
              });
              downloadLink.href = URL.createObjectURL(blob);
              resultsEl.hidden = false;
              completeProgress();
              showStatus('Done! Download ready.');
              log('Done! Download ready.');
            } else if (eventType === 'error') {
              completeProgress();
              showError(data.message);
            }
          } catch (parseErr) {
            log(`JSON parse error for ${eventType}: ${parseErr.message}`);
          }
          eventType = null;
        }
      }
    }
  } catch (err) {
    log(`Error: ${err.message}`);
    completeProgress();
    showError(`Request failed: ${err.message}`);
  } finally {
    convertBtn.disabled = false;
    setTimeout(hideStatus, 5000);
  }
});

log('Page loaded');
