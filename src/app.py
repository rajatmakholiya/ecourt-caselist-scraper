from flask import Flask, render_template, request, jsonify, send_file
import requests
from bs4 import BeautifulSoup
import os
import logging
from pathlib import Path
import datetime

# --- Logging Configuration for Flask ---
logger = logging.getLogger(__name__)
# Set to DEBUG to capture all log messages
logger.setLevel(logging.DEBUG) 
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)

# --- Path Configuration Fix ---
BASE_DIR = Path(__file__).resolve().parent.parent

app = Flask(__name__, 
            static_folder=str(BASE_DIR / 'static'), 
            template_folder=str(BASE_DIR / 'templates'))

DOWNLOAD_FOLDER = os.path.join(BASE_DIR, 'data')
if not os.path.exists(DOWNLOAD_FOLDER):
    os.makedirs(DOWNLOAD_FOLDER)

# --- CORRECT MAPPINGS & CONFIGURATION ---
STATE_CODE_MAP = {
    "Andaman and Nicobar": 28, "Andhra Pradesh": 2, "Arunachal Pradesh": 36, 
    "Assam": 6, "Bihar": 8, "Chandigarh": 27, "Chhattisgarh": 18, 
    "Delhi": 26, "Goa": 30, "Gujarat": 17, "Haryana": 14, 
    "Himachal Pradesh": 5, "Jammu and Kashmir": 12, "Jharkhand": 7, 
    "Karnataka": 3, "Kerala": 4, "Ladakh": 33, "Lakshadweep": 37, 
    "Madhya Pradesh": 23, "Maharashtra": 1, "Manipur": 25, 
    "Meghalaya": 21, "Mizoram": 19, "Nagaland": 34, "Odisha": 11, 
    "Puducherry": 35, "Punjab": 22, "Rajasthan": 9, "Sikkim": 24, 
    "Tamil Nadu": 10, "Telangana": 29, "The Dadra And Nagar Haveli And Daman And Diu": 38, 
    "Tripura": 20, "Uttar Pradesh": 13, "Uttarakhand": 15, "West Bengal": 16
}

INDIAN_STATES = sorted(STATE_CODE_MAP.keys())

# 3. E-Courts API Configuration (URLs are verified against the provided structure)
DISTRICT_API_URL = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/fillDistrict"
COMPLEX_API_URL = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/fillcomplex"
COURT_API_URL = "https://services.ecourts.gov.in/ecourtindia_v6/?p=cause_list/fillCauseList"
DOWNLOAD_API_URL = "https://services.ecourts.gov.in/ecourtindia_v6/?p=cause_list/submitCauseList"
# App tokens for different case types
CIVIL_APP_TOKEN = "515669fb592455c96c230b9ab509f29d374a94011b16595afd14d0ec91f781da"
CRIMINAL_APP_TOKEN = "c127ae2e92a0658a80373aefd58953c366f2cc617178ee69b57c8b4107a6b829"
DEFAULT_APP_TOKEN = CIVIL_APP_TOKEN  # For backwards compatibility




# --- Core Routes ---

@app.route('/')
def index():
    """Serves the main HTML page."""
    return render_template('index.html')

@app.route('/api/get_states', methods=['GET'])
def get_states():
    """Fetches the list of states from a static, hardcoded list (Alphabetical)."""
    return jsonify({
        "type": "dropdown",
        "options": INDIAN_STATES
    })

@app.route('/api/get_districts', methods=['POST'])
def get_districts():
    """Fetches districts based on selected state using the E-Courts API (requests)."""
    data = request.get_json()
    state_name = data.get('state_name')
    state_code = STATE_CODE_MAP.get(state_name)
    
    if not state_code:
        return jsonify({"type": "text_input", "error": f"No internal E-Court code found for state: {state_name}"})

    try:
        logger.info(f"Fetching districts for state code: {state_code} via API.")
        
        payload = {
            'state_code': str(state_code), 
            'ajax_req': 'true',
            'app_token': DEFAULT_APP_TOKEN
        }
        
        response = requests.post(DISTRICT_API_URL, data=payload)
        response.raise_for_status() 
        
        data = response.json()
        html_options = data.get('dist_list')
        
        if not html_options:
            raise ValueError("API response missing 'dist_list' data.")
            
        soup = BeautifulSoup(html_options, 'html.parser')
        
        districts_map = {
            opt.text.strip(): opt.get('value')
            for opt in soup.find_all('option') 
            if opt.text.strip() not in ('Select district', '') and opt.get('value')
        }
        
        districts = list(districts_map.keys())
        
        if districts:
            return jsonify({
                "type": "dropdown",
                "options": districts,
                "state_code": state_code, 
                "district_code_map": districts_map 
            })
        else:
            raise ValueError("No districts found in the API response.")

    except requests.RequestException as e:
        logger.error(f"District API Request Failed: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"District API request failed. Status: {e.response.status_code if e.response else 'Unknown'}"
        })
    except ValueError as e:
        logger.error(f"District API Data Error: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"District API data structure invalid: {e}"
        })
    except Exception as e:
        logger.error(f"Unexpected error in get_districts: {e}")
        return jsonify({"type": "text_input", "error": f"Unexpected error: {type(e).__name__}"})


@app.route('/api/get_complexes', methods=['POST'])
def get_complexes():
    """
    Fetches court complexes based on received state_code and dist_code (requests).
    """
    data = request.get_json()
    state_code = data.get('state_code')
    dist_code = data.get('dist_code')
    district_name = data.get('district_name')
    
    if not state_code or not dist_code:
        return jsonify({"type": "text_input", "error": f"Missing state or district code required for API call. State Code: {state_code}, District Code: {dist_code}"})
    
    try:
        logger.info(f"Fetching complexes for State Code: {state_code} and District Code: {dist_code} via API.")
        
        payload = {
            'state_code': str(state_code), 
            'dist_code': str(dist_code),   
            'ajax_req': 'true',
            'app_token': DEFAULT_APP_TOKEN
        }
        
        response = requests.post(COMPLEX_API_URL, data=payload)
        response.raise_for_status() 
        
        data = response.json()
        html_options = data.get('complex_list')
        
        if not html_options:
            raise ValueError("API response missing 'complex_list' data.")
            
        soup = BeautifulSoup(html_options, 'html.parser')
        
        complexes_map = {
            opt.text.strip(): opt.get('value')
            for opt in soup.find_all('option') 
            if opt.text.strip() not in ('Select court complex', '') and opt.get('value')
        }
        
        complexes = list(complexes_map.keys())

        if complexes:
            return jsonify({
                "type": "dropdown",
                "options": complexes,
                "complex_code_map": complexes_map 
            })
        else:
            raise ValueError(f"No complexes found for District: {district_name}.")

    except requests.RequestException as e:
        logger.error(f"Complex API Request Failed: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"Complex API request failed. Status: {e.response.status_code if e.response else 'Unknown'}"
        })
    except ValueError as e:
        logger.error(f"Complex API Data Error: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"Complex API data structure invalid: {e}"
        })
    except Exception as e:
        logger.error(f"Unexpected error in get_complexes: {e}")
        return jsonify({"type": "text_input", "error": f"Unexpected error: {type(e).__name__}"})


@app.route('/api/get_courts', methods=['POST'])
def get_courts():
    """
    Fetches Court Names/Judges based on Complex, District, and State Codes (requests).
    """
    data = request.get_json()
    state_code = data.get('state_code')
    dist_code = data.get('dist_code')
    complex_code = data.get('complex_code')
    complex_name = data.get('complex_name')

    if not state_code or not dist_code or not complex_code:
        return jsonify({"type": "text_input", "error": "Missing state/district/complex code required for API call."})

    try:
        logger.info(f"Fetching courts for Complex Code: {complex_code} via API.")
        
        # NOTE: Using static parameters required by the API payload example
        payload = {
            'state_code': str(state_code),
            'dist_code': str(dist_code),
            'court_complex_code': str(complex_code).split('@')[0],  # Extract clean complex code
            'est_code': '1,2,3',
            'search_act': 'undefined',
            'ajax_req': 'true',
            'app_token': DEFAULT_APP_TOKEN
        }
        
        response = requests.post(COURT_API_URL, data=payload)
        response.raise_for_status() 
        
        data = response.json()
        html_options = data.get('cause_list')
        
        if not html_options:
            raise ValueError("API response missing 'cause_list' data.")
            
        soup = BeautifulSoup(html_options, 'html.parser')
        
        # Extract Court Names (text) and Court Codes (value)
        courts_map = {}
        for opt in soup.find_all('option'):
            name = opt.text.strip()
            code = opt.get('value')
            
            # Filter out non-selectable options (dividers, 'Select Court Name', disabled)
            if code and code not in ('', 'D') and not opt.get('disabled'):
                courts_map[name] = code
        
        courts = list(courts_map.keys())

        if courts:
            return jsonify({
                "type": "dropdown",
                "options": courts,
                "court_code_map": courts_map # Send map back to JS for final download
            })
        else:
            raise ValueError(f"No courts found for Complex: {complex_name}.")

    except requests.RequestException as e:
        logger.error(f"Court API Request Failed: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"Court API request failed. Status: {e.response.status_code if e.response else 'Unknown'}"
        })
    except ValueError as e:
        logger.error(f"Court API Data Error: {e}")
        return jsonify({
            "type": "text_input",
            "error": f"Court API data structure invalid: {e}"
        })
    except Exception as e:
        logger.error(f"Unexpected error in get_courts: {e}")
        return jsonify({"type": "text_input", "error": f"Unexpected error: {type(e).__name__}"})


# --- NEW: Final Download API Endpoint ---
def final_download_api_call(payload):
    """
    Makes the direct API call to E-Courts cause list download endpoint
    """
    try:
        logger.info(f"Making API call to download cause list for date: {payload['causelist_date']}")
        logger.debug(f"Payload sent to eCourts: {payload}")
        
        response = requests.post(DOWNLOAD_API_URL, data=payload, timeout=30)
        
        try:
            data = response.json()
            logger.info(f"eCourts API full response: {data}")
        except requests.exceptions.JSONDecodeError:
            logger.error(f"eCourts API did not return JSON. Status: {response.status_code}, Response Text: {response.text}")
            return {"error": "eCourts API returned an invalid response.", "raw_response": response.text}

        response.raise_for_status()
        
        # Check for logical errors reported in the JSON
        # *** THIS IS THE FIX ***
        # The API returns 'errormsg', not 'error'
        if data.get('status') == 0 or 'errormsg' in data:
            error_msg = data.get('errormsg', 'Download failed (No error message provided by API)')
            logger.error(f"Download API Error: {error_msg}")
            return {"error": error_msg, "full_api_response": data}
            
        # Validate PDF URL exists
        if not data.get('status') == 1 or not data.get('pdf_url'):
            logger.error(f"API call successful but no PDF URL returned. Response: {data}")
            return {"error": "API response did not contain a PDF URL.", "full_api_response": data}
            
        pdf_url = data['pdf_url']
        logger.info(f"Got PDF URL: {pdf_url}")
        
        # Download the PDF with timeout
        pdf_response = requests.get(pdf_url, stream=True, timeout=30)
        pdf_response.raise_for_status()
        
        # Generate a clean filename
        clean_court_name = ''.join(c for c in payload['court_name_txt'] if c.isalnum() or c in (' ', '-', '_'))
        pdf_filename = f"CauseList_{clean_court_name}_{payload['causelist_date']}.pdf"
        output_path = os.path.join(DOWNLOAD_FOLDER, pdf_filename)
        
        # Save the PDF in chunks
        logger.info(f"Saving PDF to: {output_path}")
        with open(output_path, 'wb') as f:
            for chunk in pdf_response.iter_content(chunk_size=8192):
                if chunk:  # filter out keep-alive chunks
                    f.write(chunk)
                    
        return output_path
            
    except requests.Timeout:
        logger.error("Request timed out while downloading cause list")
        return {"error": "Request timed out. Please try again."}
    except requests.RequestException as e:
        response_text = e.response.text if e.response else "No response"
        logger.error(f"API request failed: {e}. Response: {response_text}", exc_info=True)
        return {"error": f"API request failed: {str(e)}", "raw_response": response_text}
    except Exception as e:
        logger.error(f"Unexpected error during download: {e}", exc_info=True)
        return {"error": f"Download failed: {str(e)}"}

@app.route('/api/get_captcha', methods=['POST', 'GET'])
def get_captcha():
    """
    Get CAPTCHA code from the CAPTCHA API (mock for now).
    Returns type 'captcha' and a div_captcha field for display.
    """
    try:
        # TODO: Integrate with actual CAPTCHA API
        captcha_code = "6f6f7y"  # This will be replaced with actual API call
        app_token = CRIMINAL_APP_TOKEN  # Or CIVIL_APP_TOKEN as needed
        # For display, you can use a simple div or input
        div_captcha = f'<div id="captcha_display"><strong>CAPTCHA:</strong> <span>{captcha_code}</span></div>'
        return jsonify({
            "type": "captcha",
            "captcha_code": captcha_code,
            "div_captcha": div_captcha,
            "app_token": app_token
        })
    except Exception as e:
        logger.error(f"Error fetching CAPTCHA: {e}")
        return jsonify({"error": "Failed to fetch CAPTCHA"}), 500

@app.route('/api/download/causelist', methods=['POST'])
def download_causelist():
    """
    Main endpoint for downloading cause lists using the E-Courts API directly
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON data received"}), 400
            
        # Validate required fields
        required_fields = ['court_id', 'date', 'state_code', 'dist_code', 'complex_code', 'case_type', 'court_name']
        missing_fields = [field for field in required_fields if not data.get(field)]
        if missing_fields:
            return jsonify({"error": f"Missing required fields: {', '.join(missing_fields)}"}), 400
        
        try:
            # Validate and parse date
            formatted_date = datetime.datetime.strptime(data['date'], '%Y-%m-%d').strftime('%d-%m-%Y')
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
        
        # Get CAPTCHA code
        try:
            captcha_response = get_captcha()
            if "error" in captcha_response.json:
                return jsonify({"error": "Failed to get CAPTCHA code"}), 500
            captcha_code = captcha_response.json['captcha_code']
        except Exception as e:
            logger.error(f"CAPTCHA error: {e}")
            return jsonify({"error": "Failed to get CAPTCHA code"}), 500
        
        # Process court number and case type
        court_parts = data['court_id'].split('-')
        if not court_parts[0].isdigit():
            return jsonify({"error": "Invalid court ID format"}), 400
        court_no = court_parts[0] + '^1'
        
        case_type_code = 'cri' if data['case_type'].lower() == 'criminal' else 'civ'
        
        # Construct the exact payload required by the E-Courts API
        api_data = {
            'CL_court_no': court_no,
            'causelist_date': formatted_date,
            'cause_list_captcha_code': captcha_code,
            'court_name_txt': data['court_name'],
            'state_code': str(data['state_code']),
            'dist_code': str(data['dist_code']),
            'court_complex_code': str(data['complex_code']).split('@')[0],
            'est_code': 'null',
            'cicri': case_type_code,
            'selprevdays': '0',
            'ajax_req': 'true',
            'app_token': CRIMINAL_APP_TOKEN if case_type_code == 'cri' else CIVIL_APP_TOKEN
        }
        
        # Call the download API
        result = final_download_api_call(api_data)
        
        if isinstance(result, dict) and "error" in result:
            return jsonify(result), 400
            
        # If successful, send the file
        return send_file(
            result,
            as_attachment=True,
            download_name=os.path.basename(result)
        )
            
    except Exception as e:
        logger.error(f"Error in download_causelist: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/download/causelist_conditional", methods=["POST"])
def download_causelist_conditional():
    try:
        payload = request.get_json()

        # Start session and preload homepage (like captcha fetch)
        session = requests.Session()
        home_url = "https://services.ecourts.gov.in/ecourtindia_v6/"
        session.get(home_url, headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": home_url
        })

        # Hit captcha endpoint to bind the session
        captcha_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/getCaptcha"
        session.post(captcha_url, data={
            "ajax_req": "true",
            "app_token": payload.get("app_token", "")
        }, headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0",
            "Referer": home_url
        })

        # Now submit the download request from the SAME session
        download_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/download_causelist"
        response = session.post(download_url, data=payload, headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0",
            "Referer": home_url
        })

        if "application/pdf" in response.headers.get("Content-Type", ""):
            return send_file(BytesIO(response.content), download_name="causelist.pdf", as_attachment=True)
        else:
            # Captcha might have failed — send full response back to frontend
            return jsonify({
                "error": "Invalid Captcha... ",
                "full_api_response": response.json()
            }), 400

    except Exception as e:
        logger.exception("Download failed")
        return jsonify({"error": str(e)}), 500

@app.route("/api/proxy_captcha", methods=["POST"])
def proxy_captcha():
    try:
        payload = request.get_json()
        app_token = payload.get("app_token", "")

        ecourts_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/getCaptcha"
        data = {"ajax_req": "true", "app_token": app_token}

        response = requests.post(ecourts_url, data=data, headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0"
        }, timeout=15)

        return jsonify(response.json())

    except requests.RequestException as e:
        status = e.response.status_code if e.response else 500
        response_text = e.response.text if e.response else "No response"
        logger.error(f"Captcha proxy RequestException error: {e}. Status: {status}. Response: {response_text}")
        return jsonify({"error": f"Failed to fetch captcha. Status: {status}", "raw_response": response_text}), status
    except Exception as e:
        logger.error(f"Unexpected error fetching captcha: {e}", exc_info=True)
        return jsonify({"error": "Unexpected error while fetching captcha"}), 500


if __name__ == '__main__':
    # Enable debug mode for development, disable in production
    debug_mode = os.environ.get('FLASK_ENV') == 'development'
    
    # Configure logging level based on debug mode
    if debug_mode:
        logger.setLevel(logging.DEBUG)
        app.logger.setLevel(logging.DEBUG)
    else:
        logger.setLevel(logging.INFO)
        app.logger.setLevel(logging.INFO)
    
    logger.info(f"Starting Flask app in {'DEBUG' if debug_mode else 'PRODUCTION'} mode.")
    
    # Run the application
    app.run(
        host='0.0.0.0',  # Make accessible from outside
        port=int(os.environ.get('PORT', 5000)),  # Use PORT env var or default to 5000
        debug=debug_mode,
        threaded=True  # Enable threading for better concurrent request handling
    )