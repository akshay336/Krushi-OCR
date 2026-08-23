import os
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

# Define the exact columns matching the user's Excel sheet
COLUMNS_MAPPING = {
    "applicant_name": "NAME OF APPLICANT",
    "father_husband_name": "FATHER/HUSBAND NAME",
    "mobile": "10 DIGIT MOBILE NUMBER",
    "farmer_id": "FARMER ID",
    "aadhaar": "AADHAR NUMBER",
    "date_of_birth": "DATE OF BIRTH",
    "village": "VILLAGE",
    "taluka": "TALUKA",
    "district": "DISTRICT",
    "pin_code": "PIN CODE",
    "crop": "CROP",
    "do_you_have_pump": "DO YOU..."
}

def get_google_sheet():
    """
    Connects to the Google Sheets API using service account credentials.
    """
    creds_path = os.path.join("credentials", "google-service-account.json")
    if not os.path.exists(creds_path):
        raise FileNotFoundError(
            f"Google credentials file not found at '{creds_path}'. "
            "Please upload your 'google-service-account.json' to the credentials folder."
        )
        
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    if not sheet_id:
        raise ValueError("GOOGLE_SHEET_ID is not configured in your .env file.")
        
    worksheet_name = os.getenv("GOOGLE_WORKSHEET", "Sheet1")
    
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    
    credentials = Credentials.from_service_account_file(creds_path, scopes=scopes)
    gc = gspread.authorize(credentials)
    
    spreadsheet = gc.open_by_key(sheet_id)
    worksheet = spreadsheet.worksheet(worksheet_name)
    return worksheet

def sync_to_google_sheet(rows):
    """
    Appends a list of rows to the Google Sheet.
    Each row is a dict containing the fields extracted from the form.
    """
    worksheet = get_google_sheet()
    
    # Get the current row count or values to calculate the next Serial Number (SR.NO)
    existing_records = worksheet.get_all_records()
    next_sr_no = len(existing_records) + 1
    
    rows_to_append = []
    for row in rows:
        formatted_row = [
            next_sr_no,
            row.get("applicant_name", ""),
            row.get("father_husband_name", ""),
            row.get("mobile", ""),
            row.get("farmer_id", ""),
            row.get("aadhaar", ""),
            row.get("date_of_birth", ""),
            row.get("village", ""),
            row.get("taluka", ""),
            row.get("district", ""),
            row.get("pin_code", ""),
            row.get("crop", ""),
            row.get("do_you_have_pump", "NO")
        ]
        rows_to_append.append(formatted_row)
        next_sr_no += 1
        
    # Append all rows at once to optimize API usage and avoid hit limits
    worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
    return len(rows_to_append)

def export_to_excel(rows, output_path="extracted_forms.xlsx"):
    """
    Saves the extracted rows to a local Excel (.xlsx) file.
    """
    formatted_rows = []
    for idx, row in enumerate(rows, start=1):
        formatted_row = {
            "SR.NO": idx,
            "NAME OF APPLICANT": row.get("applicant_name", ""),
            "FATHER/HUSBAND NAME": row.get("father_husband_name", ""),
            "10 DIGIT MOBILE NUMBER": row.get("mobile", ""),
            "FARMER ID": row.get("farmer_id", ""),
            "AADHAR NUMBER": row.get("aadhaar", ""),
            "DATE OF BIRTH": row.get("date_of_birth", ""),
            "VILLAGE": row.get("village", ""),
            "TALUKA": row.get("taluka", ""),
            "DISTRICT": row.get("district", ""),
            "PIN CODE": row.get("pin_code", ""),
            "CROP": row.get("crop", ""),
            "DO YOU...": row.get("do_you_have_pump", "NO")
        }
        formatted_rows.append(formatted_row)
        
    df = pd.DataFrame(formatted_rows)
    df.to_excel(output_path, index=False)
    return output_path
