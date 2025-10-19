import time
import os
import requests
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException

logger = logging.getLogger('ecourts_scraper')
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logger.addHandler(ch)

ECOURTS_URL = "https://services.ecourts.gov.in/ecourtindia_v6/"
CAUSELIST_URL = ECOURTS_URL + "?p=cause_list/"
DOWNLOAD_DIR = os.path.join(os.getcwd(), 'data')
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)

WAIT_TIME = 20
ID_MAP = {
    'state': 'state_dropdown', 
    'district': 'district_dropdown',
    'complex': 'court_complex_dropdown', 
    'court': 'court_name_dropdown',
    'date_input': 'clist_date'
}


def get_driver():
    options = webdriver.ChromeOptions()
    options.add_argument('--headless') 
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    try:
        driver = webdriver.Chrome(options=options)
        return driver
    except WebDriverException as e:
        logger.error(f"WebDriver initialization failed. Is ChromeDriver installed and in PATH? Error: {e}")
        return None

def fetch_dropdown_options(field_name, parent_value=None):
    if field_name not in ['court']:
        return {"error": "Invalid field name for scraper."}
        
    driver = None
    current_id = ID_MAP.get(field_name)
    parent_id = ID_MAP.get('complex')

    try:
        driver = get_driver()
        if not driver:
            return {"error": "Failed to initialize web driver. Check server logs."}
        
        logger.info(f"Attempting to scrape {field_name} options with parent: {parent_value}")
        driver.get(CAUSELIST_URL)

        try:
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.ID, 'ID_OF_OK_BUTTON'))).click() 
            time.sleep(1) 
        except: 
            pass 

        WebDriverWait(driver, WAIT_TIME).until(
            EC.element_to_be_clickable((By.ID, parent_id))
        )
        select = Select(driver.find_element(By.ID, parent_id))
        select.select_by_value(parent_value) 
        
        logger.info(f"Selected parent Complex value: {parent_value}.")
        time.sleep(2) 

        WebDriverWait(driver, WAIT_TIME).until(
            EC.presence_of_element_located((By.ID, current_id))
        )

        select_element = driver.find_element(By.ID, current_id)
        options = [opt.get_attribute('value') for opt in select_element.find_elements(By.TAG_NAME, 'option') if opt.text.strip() not in ('Select', '')]
        
        return {"options": options}
            
    except Exception as e:
        logger.error(f"An unexpected error occurred during scraping: {e}", exc_info=True)
        return {"error": f"Scraping failed: {type(e).__name__}. This function is obsolete."}
    finally:
        if driver:
            try:
                driver.quit()
            except Exception as e:
                logger.warning(f"Error during driver quit: {e}")


def fetch_all_courts_in_complex(complex_id):
    logger.info(f"Fetching all court IDs for complex: {complex_id}")
    result = fetch_dropdown_options('court', complex_id)
    return {"courts": result.get("options", []), "error": result.get("error")}


def download_court_causelist(complex_id, court_id, date, case_type='Civil'):
    
    driver = None
    
    try:
        driver = get_driver()
        if not driver:
            return {"error": "Failed to initialize web driver."}
        
        logger.info(f"Initiating single court download for Court: {court_id} on {date}...")
        driver.get(CAUSELIST_URL)
        
        try:
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.ID, 'ID_OF_OK_BUTTON'))).click() 
        except: pass
        
        WebDriverWait(driver, WAIT_TIME).until(
            EC.element_to_be_clickable((By.ID, ID_MAP['complex']))
        )
        Select(driver.find_element(By.ID, ID_MAP['complex'])).select_by_value(complex_id)
        time.sleep(1) 

        WebDriverWait(driver, WAIT_TIME).until(
            EC.element_to_be_clickable((By.ID, ID_MAP['court']))
        )
        Select(driver.find_element(By.ID, ID_MAP['court'])).select_by_value(court_id)
        
        driver.find_element(By.ID, ID_MAP['date_input']).send_keys(date)
        
        logger.warning("CAPTCHA step encountered. Proceeding but may fail.")
        
        submit_button = driver.find_element(By.XPATH, f"//button[text()='{case_type}']")
        submit_button.click()
        
        PDF_LINK_XPATH = "//a[contains(@href, '.pdf')]" 

        WebDriverWait(driver, WAIT_TIME).until(
            EC.presence_of_element_located((By.XPATH, PDF_LINK_XPATH))
        )
        
        pdf_element = driver.find_element(By.XPATH, PDF_LINK_XPATH)
        pdf_url = pdf_element.get_attribute('href')
        if pdf_url:
            response = requests.get(pdf_url, stream=True)
            response.raise_for_status()
            
            pdf_filename = f"CauseList_{court_id}_{date}_{case_type}.pdf"
            output_path = os.path.join(DOWNLOAD_DIR, pdf_filename)
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.info(f"PDF downloaded successfully to: {output_path}")
            return output_path
        
        return {"error": "PDF link not found after submission."}

    except Exception as e:
        logger.error(f"Error during single court download: {e}", exc_info=True)
        return {"error": f"Download failed due to unexpected error: {type(e).__name__}"}
    finally:
        if driver:
            try:
                driver.quit()
            except Exception as e:
                logger.warning(f"Error during driver quit: {e}")

def fetch_captcha_from_ecourts():
    try:
        payload = {
            "ajax_req": "true",
            "app_token": ""
        }
        ecourts_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/getCaptchaRequest"

        response = requests.post(ecourts_url, data=payload, headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0"
        })

        return response.json()
    except Exception as e:
        logger.error(f"Captcha fetch failed: {str(e)}")
        return {"error": str(e)}

def submit_causelist_request(payload):
    try:
        url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/download_causelist_conditional"

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0"
        }

        response = requests.post(url, data=payload, headers=headers)

        if response.headers.get("Content-Type", "").startswith("application/pdf"):
            return {"pdf": True, "content": response.content}
        else:
            return {
                "error": "Invalid Captcha or Request",
                "full_api_response": response.text
            }

    except Exception as e:
        return {"error": str(e)}
