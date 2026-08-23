import os
import io
import json
import base64
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

# We can import Gemini and OpenAI dynamically depending on configuration
def get_gemini_client():
    load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except ImportError:
        # Fallback to google-generativeai if google-genai is not available
        import google.generativeai as genai_legacy
        genai_legacy.configure(api_key=api_key)
        return genai_legacy

def get_openai_client():
    load_dotenv(override=True)
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        return OpenAI(api_key=api_key)
    except ImportError:
        return None

def optimize_image(image_path, max_size=(1600, 1600), quality=85):
    """
    Resizes the image to fit within max_size and compresses it as JPEG.
    Returns the raw JPEG bytes and base64 string.
    """
    img = Image.open(image_path)
    # Convert to RGB if needed (in case of PNG/RGBA)
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    img.thumbnail(max_size, Image.Resampling.LANCZOS)
    
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=quality)
    jpeg_bytes = buffer.getvalue()
    base64_str = base64.b64encode(jpeg_bytes).decode("utf-8")
    
    return jpeg_bytes, base64_str

def extract_form_data(image_path):
    """
    Performs OCR extraction on the form image using either Gemini (preferred) or OpenAI.
    """
    # Optimize image first
    _, base64_image = optimize_image(image_path)
    
    prompt = """
You are an expert AI system specializing in extracting agricultural application forms.
The form is handwritten and can contain Marathi, English, and numerical fields. 

Please extract the following fields carefully from the handwritten form:
- applicant_name: Name of the applicant (e.g. धोंडीबा रामभाऊ केमसे). Try to capture the full name.
- father_husband_name: Father or husband's name if written explicitly, or try to deduce it from the applicant's middle/last name.
- mobile: The 10-digit mobile number.
- farmer_id: The farmer ID number if present (usually an 11 or 12 digit number, e.g. next to farmer id or details).
- aadhaar: The 12-digit Aadhaar number (e.g. 660584602705).
- date_of_birth: Look for a Date of Birth or birth date. If not found or not explicitly written, return null/empty. If found, format as YYYY-MM-DD.
- village: The village name (e.g. जवळ, मुळशी).
- taluka: The taluka name (e.g. मुळशी).
- district: The district name (e.g. पुणे).
- pin_code: The 6-digit PIN code if written.
- crop: The crop name or details if mentioned.
- area_acres: The area in acres (e.g. 4 एकर or just 4).
- do_you_have_pump: Look if there's any mention of owning a pump, or returning "NO" by default if not specified or checkbox is not checked.

Strict Rules:
1. Extract numerical digits exactly as written.
2. If any field is completely missing or illegible, leave it as an empty string ("").
3. Do not invent details.
4. Translate Marathi names into English transliteration (e.g., "धोंडीबा रामभाऊ केमसे" -> "Dhondiba Rambhau Kemse", "जवळ" -> "Javal", "मुळशी" -> "Mulshi", "पुणे" -> "Pune") for the final output, as the destination sheet uses English/transliterated text. Keep digits as numbers.

Output MUST be a JSON object with these exact keys:
{
  "applicant_name": "...",
  "father_husband_name": "...",
  "mobile": "...",
  "farmer_id": "...",
  "aadhaar": "...",
  "date_of_birth": "...",
  "village": "...",
  "taluka": "...",
  "district": "...",
  "pin_code": "...",
  "crop": "...",
  "area_acres": "...",
  "do_you_have_pump": "..."
}
"""

    gemini_client = get_gemini_client()
    if gemini_client:
        # Check if it's the new Client SDK or the legacy one
        if hasattr(gemini_client, 'models'):
            print("Using Gemini API (google-genai Client)...")
            from google.genai import types
            
            # Using Gemini 3.5 Flash for multimodal OCR
            response = gemini_client.models.generate_content(
                model='gemini-3.5-flash',
                contents=[
                    types.Part.from_bytes(
                        data=base64.b64decode(base64_image),
                        mime_type='image/jpeg'
                    ),
                    prompt
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                )
            )
            return json.loads(response.text)
        else:
            print("Using Gemini API (google-generativeai legacy)...")
            # Legacy SDK fallback
            model = gemini_client.GenerativeModel('gemini-3.5-flash')
            image_data = {'mime_type': 'image/jpeg', 'data': base64.b64decode(base64_image)}
            response = model.generate_content([image_data, prompt])
            # Parse json from output text
            text = response.text
            # Clean markdown formatting if present
            if text.startswith("```json"):
                text = text[7:]
            if text.endswith("```"):
                text = text[:-3]
            return json.loads(text.strip())
            
    openai_client = get_openai_client()
    if openai_client:
        print("Using OpenAI API...")
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=1000
        )
        return json.loads(response.choices[0].message.content)
        
    raise ValueError("No valid AI API Key found. Please set GEMINI_API_KEY or OPENAI_API_KEY in the environment (.env file).")
