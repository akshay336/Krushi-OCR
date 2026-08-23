# Krushi Form OCR & Sync System

An intelligent web dashboard and background processing system designed to digitize handwritten agricultural application forms using AI-powered OCR, validate fields, and synchronize data directly with Google Sheets and Excel.

## 🚀 Features

- **AI Multimodal OCR**: Extracts handwritten fields from forms (written in Marathi/English) using the advanced **Gemini 3.5 Flash API**.
- **Marathi-to-English Transliteration**: Automatically transliterates Marathi names and locations to English characters for clean spreadsheet synchronization.
- **Smart Validation**: Validates critical fields (like 12-digit Aadhaar card numbers, 10-digit mobile numbers, and taluka/district names) and alerts reviewers of missing or warning data.
- **Interactive Review Dashboard**: A clean web interface built using Tailwind-inspired custom styles to upload forms, monitor OCR processing, manually edit/verify data, and approve entries.
- **Sync to Google Sheets**: Automatically appends verified form entries to a designated Google Sheet worksheet.
- **Export to Excel**: Instantly compile and download all extracted records as a formatted `.xlsx` spreadsheet.

## 🛠️ Tech Stack

- **Backend**: Python, FastAPI, Uvicorn
- **AI OCR Engine**: Google GenAI SDK (Gemini 3.5 Flash)
- **Data Export & Sync**: Pandas, OpenPyXL, GSpread, Google Auth
- **Frontend**: HTML5, Vanilla CSS (custom design system), JavaScript (Fetch API, dynamic UI updates)

## 📦 Setup & Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-username/krushi-form-ocr-sync.git
   cd krushi-form-ocr-sync
   ```

2. **Set up a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   Create a `.env` file in the root directory (based on `.env.example`):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GOOGLE_SHEET_ID=your_google_sheet_id_here
   GOOGLE_WORKSHEET=Sheet1
   PORT=8000
   HOST=127.0.0.1
   ```

5. **Run the application**:
   ```bash
   python -m uvicorn app:app --reload
   ```
   Open your browser and navigate to `http://127.0.0.1:8000/`.
