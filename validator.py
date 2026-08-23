import re
from datetime import datetime

def validate_mobile(value):
    if not value:
        return False
    # Remove non-digits
    digits = re.sub(r"\D", "", str(value))
    return len(digits) == 10

def validate_aadhaar(value):
    if not value:
        return False
    digits = re.sub(r"\D", "", str(value))
    return len(digits) == 12

def validate_pin(value):
    if not value:
        return False
    digits = re.sub(r"\D", "", str(value))
    return len(digits) == 6

def validate_dob(value):
    if not value:
        return True  # Optional field, if not provided it's OK but might be flagged elsewhere
    
    # Try parsing various date formats
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            datetime.strptime(str(value).strip(), fmt)
            return True
        except ValueError:
            continue
    return False

def validate_data(data):
    """
    Validates form data and returns a dictionary of validation statuses and error messages.
    """
    errors = {}
    
    # Validate Mobile
    mobile = data.get("mobile")
    if mobile:
        if not validate_mobile(mobile):
            errors["mobile"] = "Mobile number must be exactly 10 digits."
    
    # Validate Aadhaar
    aadhaar = data.get("aadhaar")
    if aadhaar:
        if not validate_aadhaar(aadhaar):
            errors["aadhaar"] = "Aadhaar number must be exactly 12 digits."
            
    # Validate PIN Code
    pin = data.get("pin_code")
    if pin:
        if not validate_pin(pin):
            errors["pin_code"] = "PIN Code must be exactly 6 digits."
            
    # Validate Date of Birth
    dob = data.get("date_of_birth")
    if dob:
        if not validate_dob(dob):
            errors["date_of_birth"] = "Date of Birth must be a valid date (e.g. YYYY-MM-DD or DD/MM/YYYY)."

    return errors
