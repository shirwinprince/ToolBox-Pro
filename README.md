# ToolBox Pro

**ToolBox Pro** is a production-ready, all-in-one online utility platform featuring **44 real, working tools** across image editing, PDF processing, document conversion, file utilities, text analysis, and productivity calculators.

Every operation runs genuinely via the **FastAPI** backend — no mock data, no dummy buttons, and automatic temporary file cleanup.

---

## Tech Stack

### Frontend
- **React 18 + Vite**
- **Tailwind CSS** (Light & Dark mode, Navy Blue + Purple SaaS aesthetic)
- **Lucide React** icons
- **Axios** (upload progress tracking & blob downloads)
- **React Router**

### Backend
- **Python FastAPI** + Uvicorn
- **Pillow, OpenCV, rembg, onnxruntime** (image editing & AI background removal)
- **PyMuPDF (fitz), pypdf, pdf2docx** (PDF manipulation & conversion)
- **python-docx, openpyxl, python-pptx, ReportLab, LibreOffice (optional headless)** (document conversion)
- **qrcode, python-barcode** (QR & barcode generation)

---

## Project Structure

```text
ToolBox-Pro/
├── backend/
│   ├── app/
│   │   ├── config/settings.py
│   │   ├── routers/
│   │   │   ├── image.py
│   │   │   ├── pdf.py
│   │   │   ├── document.py
│   │   │   ├── file.py
│   │   │   ├── text.py
│   │   │   └── productivity.py
│   │   ├── services/
│   │   │   ├── image_service.py
│   │   │   ├── pdf_service.py
│   │   │   ├── document_service.py
│   │   │   ├── file_service.py
│   │   │   ├── text_service.py
│   │   │   └── productivity_service.py
│   │   ├── utils/file_utils.py
│   │   └── main.py
│   ├── temp/
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── data/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── tools/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── .gitignore
└── README.md
```

---

## Setup Instructions

### 1. Backend Setup (FastAPI)

```bash
cd backend
python -m venv venv

# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # (or cp .env.example .env on Linux/macOS)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API documentation is available at:
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health Check: http://127.0.0.1:8000/api/health

> **Note on LibreOffice:** For highest-fidelity conversion of `.doc/.docx`, `.xls/.xlsx`, and `.ppt/.pptx` to PDF, install [LibreOffice](https://www.libreoffice.org/download/) and ensure `soffice` is on your `PATH` (or set `LIBREOFFICE_PATH` in `backend/.env`). When LibreOffice is not installed, `.docx`, `.xlsx`, `.csv`, and `.pptx` conversions automatically fall back to the built-in pure-Python engines (`python-docx`, `openpyxl`, `python-pptx` + `ReportLab`).

> **Note on rembg:** Background removal uses the real `rembg` ONNX model (`u2netp` by default for speed, selectable up to `u2net`, `isnet-general-use`, and `u2net_human_seg`). On the very first call, `rembg` downloads the ONNX weights into `~/.u2net/`.

### 2. Frontend Setup (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser. Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.

To point the frontend at a different API URL, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_BASE_URL`.

---

## Deploying to Vercel (Frontend) + Render / Docker (Backend)

Because the FastAPI backend uses heavy computer-vision & AI libraries (`rembg`, `onnxruntime`, `opencv-python-headless`, `PyMuPDF`, `pdf2docx`, `scikit-image`, LibreOffice) whose bundle exceeds Vercel's 250 MB serverless function limit, the recommended production architecture is:

- **Frontend (`frontend/`):** Hosted on **Vercel** (free, global CDN, instant previews).
- **Backend (`backend/`):** Hosted via **Docker** on **Render** (using [render.yaml](render.yaml)), **Railway**, or **Fly.io** (includes LibreOffice + pre-cached `u2netp.onnx`).

### 1. Deploy Backend (Render Blueprint — easiest)
1. Push this repository to GitHub.
2. Go to [render.com](https://render.com) → **New** → **Blueprint** → select your GitHub repository.
3. Render automatically reads `render.yaml` and builds `backend/Dockerfile` (with LibreOffice + health check `/api/health`).
4. Copy your deployed backend URL (e.g., `https://toolbox-pro-api.onrender.com`).

> **Note:** `render.yaml` already sets `CORS_ORIGIN_REGEX=^https://.*\.vercel\.app$` so Vercel production and preview deployments work automatically. If you use a custom domain, add it to `CORS_ORIGINS`.

### 2. Deploy Frontend (Vercel)
1. Go to [vercel.com](https://vercel.com) → **Add New Project** → import your GitHub repository.
2. Root `vercel.json` is preconfigured to build `frontend/` automatically (you can leave Root Directory as `/` **or** set it to `frontend` — both work thanks to `frontend/vercel.json`).
3. Add the **Environment Variable** in Vercel:
   - `VITE_API_BASE_URL` = `https://your-backend-url.onrender.com/api`
4. Click **Deploy**.

---

## Included Modules (44 Tools)

1. **Image Tools**: Background Remover (rembg), Image Compressor, Image Converter (JPG/PNG/WEBP), Image Resizer, Image Cropper, Image Rotator, Image to PDF
2. **PDF Tools**: Merge PDF, Split PDF, Compress PDF, Rotate PDF, PDF to Images, Images to PDF, Extract PDF Pages, PDF to Word, PDF to Excel
3. **Document Converters**: Word to PDF, Excel to PDF, PowerPoint to PDF, PDF to Word, PDF to Excel, TXT to PDF, PDF to JPG
4. **File Tools**: ZIP Creator, ZIP Extractor, File Size Checker, QR Code Generator, Barcode Generator, JSON Formatter, Base64 Encoder, Base64 Decoder
5. **Text Tools**: Word Counter, Character Counter, Case Converter, Text Comparison, Remove Duplicate Lines, Text Cleaner, Lorem Ipsum Generator
6. **Productivity Tools**: Password Generator, Age Calculator, Date Calculator, Percentage Calculator, GST Calculator, Unit Converter
