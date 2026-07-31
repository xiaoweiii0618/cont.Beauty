# cont.Beauty

AI-powered skin health tracking for daily skin checks, progress comparison,
product routines, lifestyle context, and long-term skin insights.

## Features

- Daily AI skin check with camera capture or image upload
- Uploaded photos can be previewed, zoomed, reset, and adjusted before analysis
- HD image-size validation and camera guidance
- Skin score, acne, redness, oiliness, moisture, pores, wrinkles, texture, and other markers
- Trends, before/after comparison, weekly report, monthly progress, and calendar heatmap views
- Product routine tracking and optional lifestyle context
- English, Mandarin Chinese, and Bahasa Melayu interfaces
- YouCam Skin Analysis API integration through a protected Python backend

## Repository structure

The project is now organized for separate Vercel and Render deployment:

```text
cont.Beauty/
├── frontend/
│   ├── index.html
│   └── script.js
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── .env.example
├── outputs/              # original local backup
├── .gitignore
└── README.md
```

`frontend/index.html` is the renamed dashboard file. `frontend/script.js`
calls the public Render backend. `backend/app.py` calls YouCam and keeps the
API key on the server.

## Local development with VSCode

From the project root:

```powershell
python -m pip install -r backend\requirements.txt
```

Create `backend/.env` locally. Do not commit it:

```env
YOUCAM_API_KEY=your-real-youcam-key
YOUCAM_API_BASE=https://yce-api-01.makeupar.com
YOUCAM_ACTIONS=hd_wrinkle,hd_pore,hd_texture,hd_acne
FRONTEND_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
```

Start the backend from the project root:

```powershell
uvicorn backend.app:app --reload --port 8000
```

Check the API:

```text
http://127.0.0.1:8000/health
```

Open `frontend/index.html` with VSCode Live Server. Do not double-click the
HTML file with a `file://` URL.

## API

```text
POST /analyze-skin
Content-Type: multipart/form-data
Fields: file, checkin_date (YYYY-MM-DD)
```

Example request:

```javascript
const formData = new FormData();
formData.append("file", imageFile);
formData.append("checkin_date", "2026-07-29");

const response = await fetch(
  "https://your-backend.onrender.com/analyze-skin",
  { method: "POST", body: formData }
);

const result = await response.json();
```

## Deployment

### Frontend on Vercel

1. Import this GitHub repository into Vercel.
2. Set **Root Directory** to `frontend`.
3. Select the static or Other framework preset.
4. Leave the build command empty.
5. Deploy.

After Render gives you a backend URL, open `frontend/script.js` and replace:

```javascript
const deployedApiBase = 'https://YOUR-BACKEND.onrender.com';
```

with your real Render URL, then commit and push again.

### Backend on Render

1. Create a Render Web Service from this GitHub repository.
2. Set **Root Directory** to `backend`.
3. Build Command:

```bash
pip install -r requirements.txt
```

4. Start Command:

```bash
uvicorn app:app --host 0.0.0.0 --port $PORT
```

5. Add these Render environment variables:

```text
YOUCAM_API_KEY=your-real-youcam-key
YOUCAM_API_BASE=https://yce-api-01.makeupar.com
YOUCAM_ACTIONS=hd_wrinkle,hd_pore,hd_texture,hd_acne
FRONTEND_ORIGINS=https://your-frontend.vercel.app
```

6. Test the deployed backend:

```text
https://your-backend.onrender.com/health
```

The response should contain:

```json
{"ok": true, "youcam_configured": true}
```

## Security

Never commit:

```text
.env
backend/.env
.streamlit/secrets.toml
```

Only commit `.env.example` with placeholder values. If a YouCam API key is
exposed, revoke it and create a new key before submission.

## Disclaimer

cont.Beauty is a skin-tracking and wellness prototype. AI scores are not a
medical diagnosis and should not replace advice from a qualified healthcare
professional.

## License

For competition demonstration and educational use.
