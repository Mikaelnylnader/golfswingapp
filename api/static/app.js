/**
 * Golf Swing Analyzer - PWA Frontend
 */

// State
let currentPhaseIndex = 0;
let phasesData = [];
let selectedFile = null;

// DOM Elements
const uploadSection = document.getElementById('upload-section');
const previewSection = document.getElementById('preview-section');
const loadingSection = document.getElementById('loading-section');
const resultsSection = document.getElementById('results-section');

const uploadArea = document.getElementById('upload-area');
const videoInput = document.getElementById('video-input');
const cameraBtn = document.getElementById('camera-btn');
const videoPreview = document.getElementById('video-preview');
const analyzeBtn = document.getElementById('analyze-btn');
const cancelBtn = document.getElementById('cancel-btn');
const newAnalysisBtn = document.getElementById('new-analysis-btn');

const prevPhaseBtn = document.getElementById('prev-phase');
const nextPhaseBtn = document.getElementById('next-phase');
const phaseTitle = document.getElementById('phase-title');
const phaseImage = document.getElementById('phase-image');
const phaseScoreBadge = document.getElementById('phase-score-badge');
const phaseRating = document.getElementById('phase-rating');
const metricsGrid = document.getElementById('metrics-grid');
const phaseDots = document.getElementById('phase-dots');

const averageScoreEl = document.getElementById('average-score');
const detectionMethodEl = document.getElementById('detection-method');

// Initialize
document.addEventListener('DOMContentLoaded', init);

function init() {
    setupEventListeners();
    setupDragDrop();
    setupSwipeGestures();
    registerServiceWorker();
}

function setupEventListeners() {
    // Upload
    uploadArea.addEventListener('click', () => videoInput.click());
    videoInput.addEventListener('change', handleFileSelect);
    cameraBtn.addEventListener('click', () => {
        videoInput.setAttribute('capture', 'environment');
        videoInput.click();
    });

    // Preview
    analyzeBtn.addEventListener('click', analyzeVideo);
    cancelBtn.addEventListener('click', resetToUpload);

    // Results navigation
    prevPhaseBtn.addEventListener('click', () => navigatePhase(-1));
    nextPhaseBtn.addEventListener('click', () => navigatePhase(1));
    newAnalysisBtn.addEventListener('click', resetToUpload);

    // Keyboard navigation
    document.addEventListener('keydown', (e) => {
        if (resultsSection.classList.contains('hidden')) return;
        if (e.key === 'ArrowLeft') navigatePhase(-1);
        if (e.key === 'ArrowRight') navigatePhase(1);
    });
}

function setupDragDrop() {
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('drag-over');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('drag-over');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('drag-over');
        const files = e.dataTransfer.files;
        if (files.length > 0 && files[0].type.startsWith('video/')) {
            handleFile(files[0]);
        }
    });
}

function setupSwipeGestures() {
    const phaseContent = document.getElementById('phase-content');
    let touchStartX = 0;
    let touchEndX = 0;

    phaseContent.addEventListener('touchstart', (e) => {
        touchStartX = e.changedTouches[0].screenX;
    }, { passive: true });

    phaseContent.addEventListener('touchend', (e) => {
        touchEndX = e.changedTouches[0].screenX;
        handleSwipe();
    }, { passive: true });

    function handleSwipe() {
        const diff = touchStartX - touchEndX;
        const threshold = 50;

        if (Math.abs(diff) > threshold) {
            if (diff > 0) {
                // Swipe left - next phase
                navigatePhase(1);
            } else {
                // Swipe right - previous phase
                navigatePhase(-1);
            }
        }
    }
}

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
}

function handleFile(file) {
    selectedFile = file;

    // Show preview
    const url = URL.createObjectURL(file);
    videoPreview.src = url;

    showSection('preview');
}

function showSection(section) {
    uploadSection.classList.add('hidden');
    previewSection.classList.add('hidden');
    loadingSection.classList.add('hidden');
    resultsSection.classList.add('hidden');

    switch (section) {
        case 'upload':
            uploadSection.classList.remove('hidden');
            break;
        case 'preview':
            previewSection.classList.remove('hidden');
            break;
        case 'loading':
            loadingSection.classList.remove('hidden');
            break;
        case 'results':
            resultsSection.classList.remove('hidden');
            break;
    }
}

async function analyzeVideo() {
    if (!selectedFile) return;

    // Show loading
    const btnText = analyzeBtn.querySelector('.btn-text');
    const btnLoading = analyzeBtn.querySelector('.btn-loading');
    btnText.classList.add('hidden');
    btnLoading.classList.remove('hidden');
    analyzeBtn.disabled = true;

    showSection('loading');

    try {
        const formData = new FormData();
        formData.append('video', selectedFile);

        const response = await fetch('/api/analyze', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Analysis failed');
        }

        const data = await response.json();
        displayResults(data);

    } catch (error) {
        console.error('Analysis error:', error);
        alert('Analysis failed: ' + error.message);
        showSection('preview');

    } finally {
        btnText.classList.remove('hidden');
        btnLoading.classList.add('hidden');
        analyzeBtn.disabled = false;
    }
}

function displayResults(data) {
    phasesData = data.phases;
    currentPhaseIndex = 0;

    // Update summary
    const avgScore = Math.round(data.summary.average_score);
    averageScoreEl.textContent = avgScore;
    detectionMethodEl.textContent = data.summary.detection_method === 'pose-based'
        ? 'AI Pose Detection'
        : 'Fallback Detection';

    // Create phase dots
    phaseDots.innerHTML = '';
    phasesData.forEach((_, index) => {
        const dot = document.createElement('div');
        dot.className = 'phase-dot' + (index === 0 ? ' active' : '');
        dot.addEventListener('click', () => goToPhase(index));
        phaseDots.appendChild(dot);
    });

    // Display first phase
    displayPhase(0);

    showSection('results');
}

function displayPhase(index) {
    if (index < 0 || index >= phasesData.length) return;

    currentPhaseIndex = index;
    const phase = phasesData[index];

    // Update title
    phaseTitle.textContent = phase.display_name;

    // Update image
    if (phase.image) {
        phaseImage.src = 'data:image/jpeg;base64,' + phase.image;
    }

    // Update score badge
    phaseScoreBadge.textContent = phase.score;
    phaseScoreBadge.className = 'score-badge ' + phase.overall_rating;

    // Update rating text
    const ratingTexts = {
        'excellent': 'Excellent',
        'good': 'Good',
        'needs_work': 'Needs Work',
        'bad': 'Needs Improvement'
    };
    phaseRating.textContent = ratingTexts[phase.overall_rating] || phase.overall_rating;

    // Update metrics
    displayMetrics(phase);

    // Update dots
    document.querySelectorAll('.phase-dot').forEach((dot, i) => {
        dot.classList.toggle('active', i === index);
    });

    // Update nav buttons
    prevPhaseBtn.disabled = index === 0;
    nextPhaseBtn.disabled = index === phasesData.length - 1;
}

function displayMetrics(phase) {
    const metrics = phase.metrics || {};
    const pga = phase.pga_reference || {};

    const metricConfig = [
        { key: 'spine_angle', name: 'Spine', pgaKey: 'spine', unit: '' },
        { key: 'shoulder_rotation', name: 'Shoulders', pgaKey: 'shoulders', unit: '' },
        { key: 'hip_rotation', name: 'Hips', pgaKey: 'hips', unit: '' },
        { key: 'knee_flex', name: 'Knee Flex', pgaKey: 'knee_flex', unit: '' }
    ];

    metricsGrid.innerHTML = metricConfig.map(m => {
        const value = Math.round(metrics[m.key] || 0);
        const pgaValue = pga[m.pgaKey] || 0;
        const diff = Math.abs(value - pgaValue);

        let rating = 'bad';
        if (diff <= 5) rating = 'excellent';
        else if (diff <= 10) rating = 'good';
        else if (diff <= 15) rating = 'needs_work';

        return `
            <div class="metric-card ${rating}">
                <div class="metric-name">${m.name}</div>
                <div class="metric-value">${value}${m.unit}</div>
                <div class="metric-reference">PGA: ${pgaValue}${m.unit}</div>
            </div>
        `;
    }).join('');
}

function navigatePhase(direction) {
    const newIndex = currentPhaseIndex + direction;
    if (newIndex >= 0 && newIndex < phasesData.length) {
        displayPhase(newIndex);
    }
}

function goToPhase(index) {
    displayPhase(index);
}

function resetToUpload() {
    selectedFile = null;
    videoInput.value = '';
    videoPreview.src = '';
    phasesData = [];
    currentPhaseIndex = 0;
    showSection('upload');
}

// Service Worker Registration
async function registerServiceWorker() {
    if ('serviceWorker' in navigator) {
        try {
            const registration = await navigator.serviceWorker.register('/sw.js');
            console.log('Service Worker registered:', registration.scope);
        } catch (error) {
            console.log('Service Worker registration failed:', error);
        }
    }
}

// PWA Install Prompt
let deferredPrompt;

window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;

    // Could show install banner here
    // For now, just log
    console.log('App can be installed');
});
