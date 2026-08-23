// Application State
let formsList = [];
let currentFilter = 'all';
let currentFormIndex = -1;
let pollInterval = null;

// Zoom and Pan Variables for Image Viewer
let scale = 1;
let rotation = 0;
let isDragging = false;
let startX = 0, startY = 0;
let offsetX = 0, offsetY = 0;

// DOM Elements
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const queueGrid = document.getElementById('queue-grid');
const reviewModal = document.getElementById('review-modal');
const reviewImage = document.getElementById('review-image');
const imageWrapper = document.getElementById('image-wrapper');
const verificationForm = document.getElementById('verification-form');
const validationBanner = document.getElementById('validation-alert-banner');

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    fetchForms();
    checkGoogleSheetsConfig();
    
    // Start background status polling
    pollInterval = setInterval(fetchForms, 3000);
});

// Setup Events
function setupEventListeners() {
    // Navigation tabs
    document.getElementById('btn-show-dashboard').addEventListener('click', (e) => {
        e.preventDefault();
        setActiveTab('dashboard-view', 'btn-show-dashboard');
    });
    document.getElementById('btn-show-help').addEventListener('click', (e) => {
        e.preventDefault();
        setActiveTab('help-view', 'btn-show-help');
    });

    // File Upload Drag & Drop
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            handleFileUpload(e.dataTransfer.files);
        }
    });
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFileUpload(fileInput.files);
        }
    });

    // Global Actions
    document.getElementById('btn-process-all').addEventListener('click', processAllPending);
    document.getElementById('btn-export-excel').addEventListener('click', downloadExcel);
    document.getElementById('btn-sync-sheets').addEventListener('click', syncToGoogleSheets);

    // Queue Filters
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            e.target.classList.add('active');
            currentFilter = e.target.dataset.filter;
            renderQueue();
        });
    });

    // Modal Events
    document.getElementById('btn-close-modal').addEventListener('click', closeModal);
    document.getElementById('btn-modal-cancel').addEventListener('click', closeModal);
    document.getElementById('btn-modal-save').addEventListener('click', saveAndVerify);
    document.getElementById('btn-modal-approve-raw').addEventListener('click', approveAnyway);
    
    // Modal Navigation
    document.getElementById('btn-modal-prev').addEventListener('click', navigatePrev);
    document.getElementById('btn-modal-next').addEventListener('click', navigateNext);

    // Image Zoom & Pan Controls
    document.getElementById('btn-zoom-in').addEventListener('click', () => {
        scale = Math.min(scale + 0.2, 5);
        updateImageTransform();
    });
    document.getElementById('btn-zoom-out').addEventListener('click', () => {
        scale = Math.max(scale - 0.2, 0.5);
        updateImageTransform();
    });
    document.getElementById('btn-rotate-cw').addEventListener('click', () => {
        rotation = (rotation + 90) % 360;
        updateImageTransform();
    });
    document.getElementById('btn-reset-view').addEventListener('click', resetImageViewer);

    // Interactive Pan (Drag to move)
    imageWrapper.addEventListener('mousedown', (e) => {
        e.preventDefault();
        isDragging = true;
        startX = e.clientX - offsetX;
        startY = e.clientY - offsetY;
        imageWrapper.style.cursor = 'grabbing';
    });

    window.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        offsetX = e.clientX - startX;
        offsetY = e.clientY - startY;
        updateImageTransform();
    });

    window.addEventListener('mouseup', () => {
        isDragging = false;
        imageWrapper.style.cursor = 'grab';
    });

    // Mouse Wheel Zoom
    imageWrapper.addEventListener('wheel', (e) => {
        e.preventDefault();
        const delta = e.deltaY > 0 ? -0.1 : 0.1;
        scale = Math.min(Math.max(scale + delta, 0.5), 5);
        updateImageTransform();
    });
}

// Set Active Tab
function setActiveTab(viewId, btnId) {
    document.querySelectorAll('.dashboard-section').forEach(sec => sec.classList.add('hidden'));
    document.getElementById(viewId).classList.remove('hidden');
    
    document.querySelectorAll('.nav-item').forEach(item => item.classList.remove('active'));
    document.getElementById(btnId).classList.add('active');
}

// File Upload Handler
async function handleFileUpload(files) {
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
        formData.append('files', files[i]);
    }
    
    showToast('Uploading files...', 'info');
    
    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        const result = await response.json();
        
        if (response.ok) {
            showToast(result.message, 'success');
            fetchForms();
        } else {
            showToast(result.detail || 'Upload failed', 'error');
        }
    } catch (err) {
        showToast('Connection error during upload', 'error');
        console.error(err);
    }
}

// Fetch Forms Queue
async function fetchForms() {
    try {
        const response = await fetch('/api/forms');
        if (response.ok) {
            formsList = await response.json();
            renderQueue();
            updateStats();
        }
    } catch (err) {
        console.error('Failed to fetch forms:', err);
    }
}

// Check Google Sheets Configuration (for indicator)
async function checkGoogleSheetsConfig() {
    const statusDot = document.querySelector('#sheet-status-indicator .status-dot');
    const statusLabel = document.querySelector('#sheet-status-indicator .status-label');
    
    // We try to trigger a mock load or check endpoint if wanted, but simpler to check env values on backend
    // Since gspread check can fail if not config, let's keep it based on whether we get sync success or check connection.
    // For now we assume Sheets setup is pending unless configured, and show appropriate status.
}

// Update Overview Stats
function updateStats() {
    const stats = { Pending: 0, Processing: 0, Verifying: 0, Ready: 0, Synced: 0, Verified: 0 };
    formsList.forEach(f => {
        if (stats[f.status] !== undefined) {
            stats[f.status]++;
        }
    });
    
    document.getElementById('stat-pending').innerText = stats.Pending;
    document.getElementById('stat-processing').innerText = stats.Processing;
    document.getElementById('stat-verifying').innerText = stats.Verifying;
    document.getElementById('stat-verified').innerText = stats.Ready + stats.Verified;
    document.getElementById('stat-synced').innerText = stats.Synced;
}

// Render Queue Cards
function renderQueue() {
    const filtered = formsList.filter(f => {
        if (currentFilter === 'all') return true;
        if (currentFilter === 'Verified') return f.status === 'Verified' || f.status === 'Ready';
        return f.status === currentFilter;
    });

    if (filtered.length === 0) {
        queueGrid.innerHTML = `
            <div class="empty-state">
                <i class="fa-solid fa-images"></i>
                <p>No forms in this category.</p>
            </div>
        `;
        return;
    }

    queueGrid.innerHTML = filtered.map((form, index) => {
        const hasData = Object.keys(form.extracted_data).length > 0;
        const displayName = hasData ? (form.extracted_data.applicant_name || form.original_filename) : form.original_filename;
        const errorCount = Object.keys(form.errors).length;
        
        let statusText = form.status;
        if (form.status === 'Verifying') statusText = `Needs Review (${errorCount})`;
        if (form.status === 'Ready') statusText = 'Ready';
        
        return `
            <div class="form-card" data-id="${form.id}">
                <div class="card-thumbnail">
                    <img src="/api/forms/${form.id}/image" alt="${form.original_filename}" loading="lazy">
                    <span class="card-status-badge status-${form.status}">${statusText}</span>
                </div>
                <div class="card-details">
                    <h4>${displayName}</h4>
                    <div class="card-meta">
                        <div>
                            <span>Uploaded:</span> 
                            <span>${new Date(form.uploaded_at).toLocaleDateString()}</span>
                        </div>
                        ${form.error_message ? `<div class="error-msg">${form.error_message}</div>` : ''}
                    </div>
                    <div class="card-actions">
                        ${form.status === 'Pending' || form.status === 'Error' ? 
                            `<button class="btn btn-primary btn-sm" onclick="processForm('${form.id}', event)">
                                <i class="fa-solid fa-wand-magic-sparkles"></i> Extract
                             </button>` : ''
                        }
                        ${form.status === 'Processing' ? 
                            `<button class="btn btn-secondary btn-sm" disabled>
                                <i class="fa-solid fa-spinner fa-spin"></i> Reading...
                             </button>` : ''
                        }
                        ${form.status !== 'Pending' && form.status !== 'Processing' ? 
                            `<button class="btn btn-secondary btn-sm" onclick="openReviewModal('${form.id}')">
                                <i class="fa-solid fa-file-signature"></i> Review
                             </button>` : ''
                        }
                        <button class="btn btn-secondary btn-sm btn-icon btn-danger" onclick="deleteForm('${form.id}', event)" title="Delete Form">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

// Trigger Form Extraction
async function processForm(formId, event) {
    if (event) event.stopPropagation();
    
    try {
        const response = await fetch(`/api/process/${formId}`, { method: 'POST' });
        if (response.ok) {
            showToast('AI Form processing started...', 'info');
            fetchForms();
        }
    } catch (err) {
        showToast('Failed to start OCR', 'error');
    }
}

// Process All Pending
async function processAllPending() {
    try {
        const response = await fetch('/api/process-all', { method: 'POST' });
        const result = await response.json();
        if (response.ok) {
            showToast(result.message, 'success');
            fetchForms();
        }
    } catch (err) {
        showToast('Connection error', 'error');
    }
}

// Delete Form
async function deleteForm(formId, event) {
    if (event) event.stopPropagation();
    if (!confirm('Are you sure you want to delete this form?')) return;
    
    try {
        const response = await fetch(`/api/forms/${formId}`, { method: 'DELETE' });
        if (response.ok) {
            showToast('Form deleted', 'success');
            fetchForms();
        }
    } catch (err) {
        showToast('Failed to delete form', 'error');
    }
}

// Open Review Modal Split Screen
function openReviewModal(formId) {
    currentFormIndex = formsList.findIndex(f => f.id === formId);
    if (currentFormIndex === -1) return;
    
    loadFormInModal(formsList[currentFormIndex]);
    reviewModal.classList.add('open');
}

// Load Form Data in Modal
function loadFormInModal(form) {
    reviewImage.src = `/api/forms/${form.id}/image`;
    resetImageViewer();
    
    // Clear validation error highlights
    document.querySelectorAll('.verification-form input').forEach(input => {
        input.classList.remove('has-error');
    });
    document.querySelectorAll('.verification-form .error-msg').forEach(span => {
        span.innerText = '';
    });
    validationBanner.classList.add('hidden');

    const data = form.extracted_data || {};
    
    // Populate Inputs
    document.getElementById('f-applicant-name').value = data.applicant_name || '';
    document.getElementById('f-father-name').value = data.father_husband_name || '';
    document.getElementById('f-mobile').value = data.mobile || '';
    document.getElementById('f-farmer-id').value = data.farmer_id || '';
    document.getElementById('f-aadhaar').value = data.aadhaar || '';
    document.getElementById('f-dob').value = data.date_of_birth || '';
    document.getElementById('f-village').value = data.village || '';
    document.getElementById('f-taluka').value = data.taluka || '';
    document.getElementById('f-district').value = data.district || '';
    document.getElementById('f-pin').value = data.pin_code || '';
    document.getElementById('f-crop').value = data.crop || '';
    document.getElementById('f-area').value = data.area_acres || '';
    document.getElementById('f-pump').value = data.do_you_have_pump || 'NO';
    
    // Check validation errors
    if (form.errors && Object.keys(form.errors).length > 0) {
        validationBanner.classList.remove('hidden');
        for (const [field, errMsg] of Object.entries(form.errors)) {
            const inputField = getInputElementByFieldName(field);
            if (inputField) {
                inputField.classList.add('has-error');
            }
            const errSpan = document.getElementById(`err-${field}`);
            if (errSpan) {
                errSpan.innerText = errMsg;
            }
        }
    }
    
    // Show/Hide manual override button
    const approveBtn = document.getElementById('btn-modal-approve-raw');
    if (form.errors && Object.keys(form.errors).length > 0) {
        approveBtn.style.display = 'block';
    } else {
        approveBtn.style.display = 'none';
    }
}

// Map database fields to input elements
function getInputElementByFieldName(field) {
    const mapping = {
        'mobile': 'f-mobile',
        'aadhaar': 'f-aadhaar',
        'pin_code': 'f-pin',
        'date_of_birth': 'f-dob'
    };
    return document.getElementById(mapping[field]);
}

// Close Modal
function closeModal() {
    reviewModal.classList.remove('open');
    reviewImage.src = '';
    currentFormIndex = -1;
    fetchForms();
}

// Image Viewer Transformation Helpers
function updateImageTransform() {
    reviewImage.style.transform = `translate(${offsetX}px, ${offsetY}px) scale(${scale}) rotate(${rotation}deg)`;
}

function resetImageViewer() {
    scale = 1;
    rotation = 0;
    offsetX = 0;
    offsetY = 0;
    updateImageTransform();
}

// Save and Verify Modal Form
async function saveAndVerify() {
    if (currentFormIndex === -1) return;
    const form = formsList[currentFormIndex];
    
    const payload = {
        applicant_name: document.getElementById('f-applicant-name').value,
        father_husband_name: document.getElementById('f-father-name').value,
        mobile: document.getElementById('f-mobile').value,
        farmer_id: document.getElementById('f-farmer-id').value,
        aadhaar: document.getElementById('f-aadhaar').value,
        date_of_birth: document.getElementById('f-dob').value,
        village: document.getElementById('f-village').value,
        taluka: document.getElementById('f-taluka').value,
        district: document.getElementById('f-district').value,
        pin_code: document.getElementById('f-pin').value,
        crop: document.getElementById('f-crop').value,
        area_acres: document.getElementById('f-area').value,
        do_you_have_pump: document.getElementById('f-pump').value
    };
    
    try {
        const response = await fetch(`/api/update/${form.id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const result = await response.json();
        if (response.ok) {
            showToast('Form verified and saved successfully', 'success');
            
            // Reload updated state
            formsList[currentFormIndex] = result.form;
            
            if (Object.keys(result.form.errors).length === 0) {
                // Form is fully verified. Navigate to next automatically.
                navigateNext();
            } else {
                // Still has errors, reload modal view to display errors
                loadFormInModal(result.form);
            }
        }
    } catch (err) {
        showToast('Error saving data', 'error');
    }
}

// Approve Anyway (Overriding validation warnings)
async function approveAnyway() {
    if (currentFormIndex === -1) return;
    const form = formsList[currentFormIndex];
    
    try {
        const response = await fetch(`/api/approve/${form.id}`, { method: 'POST' });
        const result = await response.json();
        if (response.ok) {
            showToast('Form manual approval saved', 'success');
            formsList[currentFormIndex] = result.form;
            navigateNext();
        }
    } catch (err) {
        showToast('Approval error', 'error');
    }
}

// Modal Queue Navigation
function navigatePrev() {
    if (currentFormIndex <= 0) return;
    currentFormIndex--;
    loadFormInModal(formsList[currentFormIndex]);
}

function navigateNext() {
    if (currentFormIndex === -1 || currentFormIndex >= formsList.length - 1) {
        // We reached the end, close the modal
        closeModal();
        return;
    }
    currentFormIndex++;
    loadFormInModal(formsList[currentFormIndex]);
}

// Sync Approved data to Google Sheets
async function syncToGoogleSheets() {
    showToast('Syncing records with Google Sheets...', 'info');
    
    try {
        const response = await fetch('/api/sync', { method: 'POST' });
        const result = await response.json();
        
        if (response.ok) {
            showToast(result.message, 'success');
            fetchForms();
        } else {
            showToast(result.detail || 'Google Sheets sync failed', 'error');
        }
    } catch (err) {
        showToast('Connection error during sync', 'error');
    }
}

// Download Excel File
function downloadExcel() {
    showToast('Downloading Excel file...', 'info');
    window.location.href = '/api/export';
}

// Toast System
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.className = `toast show ${type}`;
    toast.innerHTML = `
        <i class="fa-solid ${
            type === 'success' ? 'fa-circle-check' : 
            type === 'error' ? 'fa-circle-xmark' : 'fa-circle-info'
        }"></i>
        <span>${message}</span>
    `;
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 4000);
}
