import os
import uuid
import json
import logging
from datetime import datetime
from typing import List, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ocr import extract_form_data
from validator import validate_data
from sheet_sync import sync_to_google_sheet, export_to_excel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

app = FastAPI(title="Krushi Form OCR & Sync Dashboard")

# Paths
UPLOAD_DIR = "uploads"
DATABASE_FILE = "database.json"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# Helper function to read/write database
def load_db() -> Dict[str, Any]:
    if not os.path.exists(DATABASE_FILE):
        return {}
    try:
        with open(DATABASE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading database: {e}")
        return {}

def save_db(data: Dict[str, Any]):
    try:
        with open(DATABASE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Error saving database: {e}")

# Pydantic models for update request
class FormDataUpdate(BaseModel):
    applicant_name: str
    father_husband_name: str
    mobile: str
    farmer_id: str
    aadhaar: str
    date_of_birth: str = ""
    village: str
    taluka: str
    district: str
    pin_code: str
    crop: str
    area_acres: str = ""
    do_you_have_pump: str = "NO"

# Initialize empty database if not present
if not os.path.exists(DATABASE_FILE):
    save_db({})

# Serve static files (HTML, CSS, JS)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    return FileResponse("static/index.html")

@app.post("/api/upload")
async def upload_forms(files: List[UploadFile] = File(...)):
    db = load_db()
    uploaded_items = []
    
    for file in files:
        if not file.filename.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
            
        file_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]
        save_filename = f"{file_id}{ext}"
        save_path = os.path.join(UPLOAD_DIR, save_filename)
        
        # Save file locally
        with open(save_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            
        # Add to database
        db[file_id] = {
            "id": file_id,
            "original_filename": file.filename,
            "filename": save_filename,
            "path": save_path,
            "status": "Pending",  # Pending, Processing, Ready, Verifying, Verified, Synced, Error
            "extracted_data": {},
            "errors": {},
            "uploaded_at": datetime.now().isoformat(),
            "processed_at": None,
            "error_message": None
        }
        uploaded_items.append(db[file_id])
        
    save_db(db)
    return {"message": f"Successfully uploaded {len(uploaded_items)} files.", "files": uploaded_items}

@app.get("/api/forms")
def get_forms():
    db = load_db()
    # Return forms sorted by upload time (newest first)
    forms_list = list(db.values())
    forms_list.sort(key=lambda x: x.get("uploaded_at", ""), reverse=True)
    return forms_list

@app.get("/api/forms/{form_id}")
def get_form(form_id: str):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
    return db[form_id]

@app.get("/api/forms/{form_id}/image")
def get_form_image(form_id: str):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
    return FileResponse(db[form_id]["path"])

def process_single_form(form_id: str):
    db = load_db()
    if form_id not in db:
        return
        
    item = db[form_id]
    item["status"] = "Processing"
    item["error_message"] = None
    save_db(db)
    
    try:
        # Extract data using AI OCR
        extracted = extract_form_data(item["path"])
        item["extracted_data"] = extracted
        
        # Validate extracted data
        errors = validate_data(extracted)
        item["errors"] = errors
        
        # Update status based on validation
        if errors:
            item["status"] = "Verifying"
        else:
            item["status"] = "Ready"
            
        item["processed_at"] = datetime.now().isoformat()
        
    except Exception as e:
        logger.error(f"Error processing form {form_id}: {e}")
        item["status"] = "Error"
        item["error_message"] = str(e)
        
    db[form_id] = item
    save_db(db)

@app.post("/api/process/{form_id}")
def process_form(form_id: str, background_tasks: BackgroundTasks):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
        
    # Run in background to not block the request
    background_tasks.add_task(process_single_form, form_id)
    return {"message": "Processing started", "id": form_id}

@app.post("/api/process-all")
def process_all_pending(background_tasks: BackgroundTasks):
    db = load_db()
    count = 0
    for form_id, item in db.items():
        if item["status"] in ("Pending", "Error"):
            background_tasks.add_task(process_single_form, form_id)
            count += 1
    return {"message": f"Started processing {count} pending forms."}

@app.put("/api/update/{form_id}")
def update_form_data(form_id: str, payload: FormDataUpdate):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
        
    item = db[form_id]
    updated_data = payload.model_dump()
    
    # Run validations again on the edited data
    errors = validate_data(updated_data)
    
    item["extracted_data"] = updated_data
    item["errors"] = errors
    
    # User updated it manually, if there are still validation warnings, status is 'Verifying'
    # but the user can force approve it. Let's make a transition to 'Verified' if approved
    if errors:
        item["status"] = "Verifying"
    else:
        item["status"] = "Verified"
        
    db[form_id] = item
    save_db(db)
    return {"message": "Data updated successfully", "form": item}

@app.post("/api/approve/{form_id}")
def approve_form(form_id: str):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
        
    item = db[form_id]
    # Mark as verified (overriding errors if any)
    item["status"] = "Verified"
    db[form_id] = item
    save_db(db)
    return {"message": "Form marked as verified", "form": item}

@app.post("/api/sync")
def sync_to_sheets():
    db = load_db()
    # Find all Verified or Ready items
    items_to_sync = [
        item for item in db.values() 
        if item["status"] in ("Verified", "Ready") and item.get("extracted_data")
    ]
    
    if not items_to_sync:
        return {"message": "No verified or ready rows to sync."}
        
    rows_data = [item["extracted_data"] for item in items_to_sync]
    
    try:
        sync_to_google_sheet(rows_data)
        
        # Mark synced items
        for item in items_to_sync:
            item["status"] = "Synced"
        save_db(db)
        
        return {"message": f"Successfully synced {len(items_to_sync)} rows to Google Sheets."}
    except Exception as e:
        logger.error(f"Error syncing to Google Sheet: {e}")
        raise HTTPException(status_code=500, detail=f"Google Sheets sync failed: {str(e)}")

@app.get("/api/export")
def export_excel():
    db = load_db()
    # Export all forms with extracted data
    all_data = [
        item["extracted_data"] 
        for item in db.values() 
        if item.get("extracted_data")
    ]
    
    if not all_data:
        raise HTTPException(status_code=400, detail="No extracted data available to export.")
        
    filepath = "extracted_forms.xlsx"
    try:
        export_to_excel(all_data, filepath)
        return FileResponse(
            filepath, 
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"extracted_forms_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
    except Exception as e:
        logger.error(f"Excel export failed: {e}")
        raise HTTPException(status_code=500, detail=f"Excel export failed: {str(e)}")
        
@app.delete("/api/forms/{form_id}")
def delete_form(form_id: str):
    db = load_db()
    if form_id not in db:
        raise HTTPException(status_code=404, detail="Form not found")
        
    # Delete file
    try:
        if os.path.exists(db[form_id]["path"]):
            os.remove(db[form_id]["path"])
    except Exception as e:
        logger.error(f"Error deleting file {db[form_id]['path']}: {e}")
        
    # Delete from database
    del db[form_id]
    save_db(db)
    return {"message": "Form deleted successfully"}
