/* Browser-side connector. The YouCam key stays in backend/.env or .streamlit/secrets.toml. */
(function () {
  const localHosts = ['localhost', '127.0.0.1', '::1'];
  // Replace this with the Render URL after deploying the backend.
  const deployedApiBase = 'https://YOUR-BACKEND.onrender.com';
  const defaultApiBase = localHosts.includes(window.location.hostname)
    ? 'http://127.0.0.1:8000'
    : deployedApiBase;
  const apiBase = (window.DERMA_API_URL || defaultApiBase).replace(/\/$/, '');

  async function analyzeSkinPhoto(file, checkinDate) {
    if (!file) throw new Error('Please capture or select a photo first.');
    const formData = new FormData();
    formData.append('file', file, file.name || 'skin-selfie.jpg');
    if (checkinDate) formData.append('checkin_date', checkinDate);
    let response;
    try {
      response = await fetch(`${apiBase}/analyze-skin`, { method: 'POST', body: formData });
    } catch (error) {
      throw new Error(`Cannot connect to Python backend at ${apiBase}. Start uvicorn, or open the deployed dashboard URL.`);
    }
    let payload;
    try { payload = await response.json(); } catch { payload = { detail: 'Backend returned an invalid response.' }; }
    if (!response.ok) {
      const detail = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail || payload);
      throw new Error(detail);
    }
    return payload;
  }

  window.dermaApi = { analyzeSkinPhoto, apiBase };
})();
