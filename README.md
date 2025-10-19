
# eCourt Cause List Fetcher

This project is a Python-based scraper that automates the retrieval of cause list data from the Indian eCourt Services website. It simulates browser behavior to fetch the captcha image, solve it (manually or via OCR), and submit form data to receive the cause list JSON.

## Prerequisites

- Python 3.8 or above
- pip (Python package manager)
- Google Tesseract-OCR (if using OCR for captcha solving)

## Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/your-username/ecourt-cause-list-fetcher.git
   cd ecourt-cause-list-fetcher
   ```

2. **Create a virtual environment (optional but recommended)**

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **(Optional) Install Tesseract OCR**

   - On Ubuntu:

     ```bash
     sudo apt update
     sudo apt install tesseract-ocr
     ```

   - On macOS (using Homebrew):

     ```bash
     brew install tesseract
     ```

   - On Windows: Download from [Tesseract GitHub Releases](https://github.com/tesseract-ocr/tesseract)

## How to Run

1. **Prepare your configuration**

   Update the parameters such as `state_code`, `dist_code`, `court_complex_code`, `causelist_date`, and others inside the main script file or a configuration file as applicable.

2. **Run the script**

   ```bash
   python main.py
   ```

   If the captcha is not solved automatically, the script may display the image and ask you to enter the code manually.

## Common Issues

- **Invalid Captcha**: Ensure the captcha is being entered correctly. Automatic OCR might fail; try entering manually.
- **403/404 Errors**: The API or URL structure may have changed. Check the source website.
- **Tesseract Not Found**: Make sure Tesseract is installed and accessible via PATH.

## Notes

- The app token must be fetched dynamically before making the cause list request.
- Use sessions to preserve cookies between requests.

## License

This project is open-source and available under the MIT License.
