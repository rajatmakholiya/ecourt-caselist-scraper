document.addEventListener("DOMContentLoaded", (event) => {
  document.getElementById("date_input").valueAsDate = new Date();

  // Initialize global context to store codes needed for cascading POST requests
  window.codeContext = {
    current_state_code: null,
    district_code_map: {},
    complex_code_map: {},
    court_code_map: {}, // Initialize court_code_map
    captcha_app_token: null, // Initialize captcha_app_token
  };

  // Track selected district and complex globally
  window.selectedDistrict = null;
  window.selectedComplex = null;

  fetchStates();
  fetchCaptchaFromApi(); // Fetch captcha on page load
});

// --- LOGGING FUNCTION ---
function logMessage(message, isError = false) {
  const logsDiv = document.getElementById("app-logs");
  const timestamp = new Date().toLocaleTimeString();
  const messageSpan = document.createElement("span");
  messageSpan.className = isError ? "log-error" : "log-info";
  messageSpan.innerHTML = `[${timestamp}] ${message}<br>`;
  logsDiv.prepend(messageSpan);
}

// --- Dynamic Input Generation ---
function createInputField(
  wrapperId,
  elementId,
  labelText,
  placeholderText,
  disableState = false
) {
  const wrapper = document.getElementById(wrapperId);
  const existingSelect = document.getElementById(
    elementId.replace("_input", "_select")
  );
  if (existingSelect) existingSelect.remove();

  const label =
    wrapper.querySelector("label") || document.createElement("label");
  label.setAttribute("for", elementId);
  label.textContent = labelText;

  let input = document.getElementById(elementId);
  if (!input || input.tagName !== "INPUT") {
    input = document.createElement("input");
    input.setAttribute("type", "text");
    input.setAttribute("id", elementId);
    wrapper.appendChild(input);
  }

  input.setAttribute("placeholder", placeholderText);
  input.disabled = disableState;

  if (elementId !== "court_input") {
    input.setAttribute("onchange", `handleInputChange('${elementId}')`);
  } else {
    input.removeAttribute("onchange");
  }

  wrapper.innerHTML = "";
  wrapper.appendChild(label);
  wrapper.appendChild(input);
  return input;
}

function createDropdownField(wrapperId, elementId, labelText, options) {
  const wrapper = document.getElementById(wrapperId);
  const existingInput = document.getElementById(
    elementId.replace("_select", "_input")
  );
  if (existingInput) existingInput.remove();

  const label =
    wrapper.querySelector("label") || document.createElement("label");
  label.setAttribute("for", elementId);
  label.textContent = labelText;

  let select = document.getElementById(elementId);
  if (!select || select.tagName !== "SELECT") {
    select = document.createElement("select");
    select.setAttribute("id", elementId);
    select.setAttribute(
      "onchange",
      `handleDropdownChange('${elementId}', this.value)`
    );
    wrapper.innerHTML = "";
    wrapper.appendChild(label);
    wrapper.appendChild(select);
  }

  let defaultPrompt = `-- Select ${labelText.split(":")[0]} --`;
  select.innerHTML = `<option value="">${defaultPrompt}</option>`;

  options.forEach((opt) => {
    const option = document.createElement("option");
    option.value = opt;
    option.textContent = opt;
    select.appendChild(option);
  });

  select.disabled = false;
  return select;
}

// --- Cascading Change Handlers ---
function handleInputChange(elementId) {
  const value = document.getElementById(elementId).value;
  const decodedValue = decodeURIComponent(value);
  if (elementId === "state_input") fetchDistricts(decodedValue);
  else if (elementId === "district_input") fetchComplexes(decodedValue);
  else if (elementId === "complex_input") fetchCourts(decodedValue);
}

function handleDropdownChange(elementId, value) {
  const decodedValue = decodeURIComponent(value);
  if (elementId === "state_select") fetchDistricts(decodedValue);
  else if (elementId === "district_select") {
    window.selectedDistrict = decodedValue;
    fetchComplexes(decodedValue);
  } else if (elementId === "complex_select") {
    window.selectedComplex = decodedValue;
    fetchCourts(decodedValue);
  }
}

// --- Data Fetching and Upgrade/Degradation Logic ---
async function fetchData(field, parentValue) {
  const fieldMap = {
    state: {
      wrapperId: "state_wrapper",
      label: "State Name:",
      selectId: "state_select",
      inputId: "state_input",
      placeholder: "Select State",
    },
    district: {
      wrapperId: "district_wrapper",
      label: "District:",
      selectId: "district_select",
      inputId: "district_input",
      placeholder: "Enter District Name (e.g., MUMBAI)",
    },
    complex: {
      wrapperId: "complex_wrapper",
      label: "Court Complex: (Mandatory)",
      selectId: "complex_select",
      inputId: "complex_input",
      placeholder: "Enter Court Complex Name",
    },
    court: {
      wrapperId: "court_wrapper",
      label: "Specific Court Name: (Optional)",
      selectId: "court_select",
      inputId: "court_input",
      placeholder: "Enter Specific Court Name",
    },
  };

  const config = fieldMap[field];
  logMessage(`Attempting to fetch real-time ${field} options...`, false);

  let url = `/api/get_${field}s`;
  if (field === "complex") {
    url = "/api/get_complexes";
  }

  let fetchOptions = { method: "GET" };
  let jsonBody = {};

  if (field === "district") {
    jsonBody = { state_name: parentValue };
    fetchOptions = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(jsonBody),
    };
  } else if (field === "complex") {
    const districtName = parentValue;
    const distCode = window.codeContext.district_code_map[districtName];
    const stateCode = window.codeContext.current_state_code;

    if (!stateCode || !distCode) {
      logMessage(
        `ERROR: Cannot proceed. Missing required state/district codes for Complex API.`,
        true
      );
      createInputField(
        config.wrapperId,
        config.inputId,
        config.label,
        config.placeholder,
        false
      );
      return;
    }

    jsonBody = {
      state_code: Number(stateCode),
      dist_code: Number(distCode),
      district_name: districtName, // Pass name for logging on server
    };
    fetchOptions = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(jsonBody),
    };
  } else if (field === "court") {
    const complexName = parentValue;
    const complexCode = window.codeContext.complex_code_map[complexName];
    const stateCode = window.codeContext.current_state_code;
    const distCode =
      window.codeContext.district_code_map[window.selectedDistrict];

    if (!stateCode || !distCode || !complexCode) {
      logMessage(
        `ERROR: Cannot proceed. Missing required state/district/complex codes for Court API.`,
        true
      );
      createInputField(
        config.wrapperId,
        config.inputId,
        config.label,
        config.placeholder,
        false
      );
      return;
    }

    jsonBody = {
      state_code: Number(stateCode),
      dist_code: Number(distCode),
      complex_code: complexCode,
      complex_name: complexName,
    };
    fetchOptions = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(jsonBody),
    };
    url = "/api/get_courts";
  }

  try {
    const response = await fetch(url, fetchOptions);
    const data = await response.json();

    if (response.ok && data.type === "dropdown") {
      createDropdownField(
        config.wrapperId,
        config.selectId,
        config.label,
        data.options
      );
      logMessage(
        `SUCCESS: Upgraded ${field} to a dropdown for selection.`,
        false
      );

      // --- CRITICAL: Store Codes for next step ---
      if (field === "district") {
        window.codeContext.current_state_code = data.state_code;
        window.codeContext.district_code_map = data.district_code_map;
      } else if (field === "complex") {
        window.codeContext.complex_code_map = data.complex_code_map;
      } else if (field === "court") {
        window.codeContext.court_code_map = data.court_code_map;
      }
    } else {
      createInputField(
        config.wrapperId,
        config.inputId,
        config.label,
        config.placeholder,
        false
      );
      logMessage(`Failed to fetch ${field} options. Use the text input.`, true);
    }
  } catch (e) {
    createInputField(
      config.wrapperId,
      config.inputId,
      config.label,
      config.placeholder,
      false
    );
    logMessage(`Network error for ${field}. Use the text input.`, true);
    console.error(e);
  }
}

// --- Cascading Fetch Calls (Triggered by user interaction) ---
function resetDependentFields(currentState) {
  const fieldsToReset = [];

  if (currentState === "state_select" || currentState === "state_input") {
    fieldsToReset.push("district", "complex", "court");
    // Clear stored codes when State changes
    window.codeContext = {
      current_state_code: null,
      district_code_map: {},
      complex_code_map: {},
      court_code_map: {},
      captcha_app_token: window.codeContext.captcha_app_token, // Preserve captcha token
    };
  } else if (
    currentState === "district_select" ||
    currentState === "district_input"
  ) {
    fieldsToReset.push("complex", "court");
    window.codeContext.complex_code_map = {};
    window.codeContext.court_code_map = {};
  } else if (
    currentState === "complex_select" ||
    currentState === "complex_input"
  ) {
    fieldsToReset.push("court");
    window.codeContext.court_code_map = {};
  }

  fieldsToReset.forEach((field) => {
    const config = {
      district: {
        wrapperId: "district_wrapper",
        inputId: "district_input",
        label: "District:",
        placeholder: "Select a State first",
      },
      complex: {
        wrapperId: "complex_wrapper",
        inputId: "complex_input",
        label: "Court Complex: (Mandatory)",
        placeholder: "Select District first",
      },
      court: {
        wrapperId: "court_wrapper",
        inputId: "court_input",
        label: "Specific Court Name: (Optional)",
        placeholder: "Select Court Complex first",
      },
    };
    const c = config[field];
    const isDisabled = field === "district" ? false : true; // Only district is enabled
    createInputField(
      c.wrapperId,
      c.inputId,
      c.label,
      c.placeholder,
      isDisabled
    );
  });
}

function fetchStates() {
  fetchData("state", null);
  resetDependentFields("state_select");
}

function fetchDistricts(stateValue) {
  resetDependentFields("state_select");
  if (stateValue) {
    fetchData("district", stateValue);
  }
}

function fetchComplexes(districtValue) {
  resetDependentFields("district_select");
  if (districtValue) {
    fetchData("complex", districtValue);
  }
}

function fetchCourts(complexValue) {
  resetDependentFields("complex_select"); // Reset only court field
  if (
    complexValue &&
    window.codeContext.complex_code_map &&
    window.codeContext.complex_code_map[complexValue]
  ) {
    fetchData("court", complexValue);
  }
}


// --- *** NEW HELPER FUNCTION *** ---
// This function renders the captcha HTML from the API
function displayCaptchaHtml(captchaHtml, appToken) {
  let wrapper = document.getElementById("captcha_wrapper");
  if (!wrapper) {
    logMessage(
      "captcha_wrapper not found in DOM. Please add <div id='captcha_wrapper'></div> to your form.",
      true
    );
    return;
  }

  // Fix relative URLs in div_captcha to absolute URLs
  let fixedHtml = captchaHtml.replace(
    /(src|data|href)=("|')\/(ecourtindia_v6|images|vendor)/g,
    `$1=$2https://services.ecourts.gov.in/$3`
  );
  // Remove original refresh and play audio buttons
  fixedHtml = fixedHtml.replace(/<a[^>]*refresh[^>]*>.*?<\/a>/gs, "");
  fixedHtml = fixedHtml.replace(
    /<a[^>]*captcha_play_button[^>]*>.*?<\/a>/gs,
    ""
  );

  // Inject only Lucide refresh icon
  const lucideRefresh = `<button id="lucide_refresh_btn" type="button" title="Refresh Captcha" style="background:none;border:none;vertical-align:middle;cursor:pointer;margin-left:8px;display:flex;align-items:center;">\
<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"black\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" class=\"lucide lucide-refresh-ccw-icon lucide-refresh-ccw\"><path d=\"M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\"/><path d=\"M3 3v5h5\"/><path d=\"M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16\"/><path d=\"M16 16h5v5\"/></svg></button>`;
  
  let tempDiv = document.createElement("div");
  tempDiv.innerHTML = fixedHtml;
  const img = tempDiv.querySelector('img[id^="captcha_image"]');
  
  if (img) {
    // Wrap image and button in flex container
    const flexWrap = document.createElement('div');
    flexWrap.style.display = 'flex';
    flexWrap.style.alignItems = 'center';
    flexWrap.appendChild(img.cloneNode(true));
    flexWrap.innerHTML += lucideRefresh;
    img.replaceWith(flexWrap);
  }
  
  // Add input for captcha entry
  tempDiv.innerHTML +=
    '<input id="captcha_input" type="text" placeholder="Enter CAPTCHA" style="margin-top:8px;" />';
  
  // Render the new captcha
  wrapper.innerHTML = tempDiv.innerHTML;
  
  // Store the new app_token
  window.codeContext.captcha_app_token = appToken;
  
  // Wire up the new Lucide refresh button
  const refreshBtn = document.getElementById("lucide_refresh_btn");
  if (refreshBtn) refreshBtn.onclick = window.refreshCaptcha;
}

// --- CAPTCHA Fetch and Display from Backend Proxy ---
async function fetchCaptchaFromApi() {
  logMessage("Fetching real captcha from backend proxy...");
  try {
    const res = await fetch("/api/proxy_captcha", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ajax_req: "true", app_token: "" }),
    });
    const data = await res.json();
    if (res.ok && data.div_captcha) {
      // Use the new helper function to display the captcha
      displayCaptchaHtml(data.div_captcha, data.app_token);
      logMessage("Captcha loaded from backend proxy.");
    } else {
        logMessage(`Failed to fetch captcha from backend proxy. Server said: ${data.error || 'Unknown error'}`, true);
    }
  } catch (e) {
    logMessage(
      "Network error while fetching captcha from backend proxy.",
      true
    );
  }
}
// Provide a global refreshCaptcha function for the captcha refresh button
window.refreshCaptcha = function () {
  fetchCaptchaFromApi();
};

// --- Updated Download Function ---
async function downloadCauseListConditional() {
  const date = document.getElementById("date_input").value;
  const captchaInput = document.getElementById("captcha_input")?.value;
  
  const getValue = (selectId, inputId) => {
    const selectElement = document.getElementById(selectId);
    const inputElement = document.getElementById(inputId);
    if (selectElement && selectElement.value) return selectElement.value.trim();
    if (inputElement && inputElement.value) return inputElement.value.trim();
    return null;
  };

  const complex_name = getValue("complex_select", "complex_input");
  const complex_code = window.codeContext.complex_code_map[complex_name];
  const court_name = getValue("court_select", "court_input");
  const court_no = window.codeContext.court_code_map[court_name]; // Get dynamic code from map
  const case_type = document.getElementById("case_type_select").value;
  const state_code = window.codeContext.current_state_code;
  const dist_code =
    window.codeContext.district_code_map[window.selectedDistrict];

  if (!date || !complex_code || !court_no || !captchaInput || !court_name) {
    logMessage(
      "Date, Court Complex, Specific Court, and Captcha are all mandatory fields.",
      true
    );
    return;
  }

  const formatted_date = new Date(date)
    .toLocaleDateString("en-GB")
    .split("/")
    .join("-");
  
  const cicri = case_type.toLowerCase() === "criminal" ? "cri" : "civ";
  
  const payload = {
    CL_court_no: court_no,
    causelist_date: formatted_date,
    cause_list_captcha_code: captchaInput,
    court_name_txt: court_name,
    state_code: String(state_code),
    dist_code: String(dist_code),
    court_complex_code: String(complex_code).split("@")[0],
    est_code: "null",
    cicri: cicri,
    selprevdays: "0",
    ajax_req: "true",
    app_token: window.codeContext.captcha_app_token || "", // Send token or empty string
  };

  try {
    logMessage("Initiating Single Court Download...", false);
    const response = await fetch("/api/download/causelist_conditional", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    
    if (response.ok) {
      const disposition = response.headers.get("Content-Disposition");
      let filename = "causelist_download.pdf";
      if (disposition && disposition.indexOf('filename=') !== -1) {
          filename = disposition.split('filename=')[1].split(';')[0].replace(/"/g, "");
      }
      
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.style.display = "none";
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      a.remove();
      logMessage(`Download successful for ${filename}!`, false);

      // Success! Refresh the captcha for the next download
      fetchCaptchaFromApi();

    } else {
      const errorData = await response.json();
      logMessage(
        `Download failed: ${errorData.error || response.statusText}`,
        true
      );
      
      // *** THIS IS THE FIX ***
      // Check if the API sent back a new captcha and display it
      if (errorData.full_api_response && errorData.full_api_response.div_captcha) {
        logMessage("Invalid Captcha. Refreshing captcha image automatically...", true);
        displayCaptchaHtml(
          errorData.full_api_response.div_captcha,
          errorData.full_api_response.app_token
        );
      }
    }
  } catch (e) {
    logMessage("Network error during file download.", true);
    console.error(e);
  }
}