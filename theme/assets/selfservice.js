(() => {
    'use strict';

    // ===========================
    // DOM ELEMENT REFERENCES
    // ===========================
    const mainContent = document.getElementById('main-content');
    const backBtn = document.getElementById('back-btn');
    const cartBtn = document.getElementById('cart-btn');
    const cartCount = document.getElementById('cart-count');
    const logoutBtn = document.getElementById('logout-btn');
    const breadcrumbContainer = document.getElementById('breadcrumb-container');
    const backToTopBtn = document.getElementById('back-to-top');
    const homeFooterBtn = document.getElementById('home-footer-btn');
    const adminTrigger = document.getElementById('admin-trigger');

    // ===========================
    // STATE MANAGEMENT
    // ===========================
    const state = {
        parts: [],
        cart: [],
        currentView: 'home',
        selectedCategory: null,
        searchResults: [],
        activeSearchFilter: 'all',
        orderHistory: [],
        activeServices: [],
        categories: [],
        navigationHistory: [],
        technicians: [],

        // Service-specific state
        activeReg: null,
        serviceSearchQuery: '',
        currentStatusFilter: 'all',
        currentWorkDoneReg: null,

        // Inline Service History state (Home dashboard)
        serviceHistoryOpen: false,
        serviceHistoryQuery: '',
        serviceHistoryLastSearched: '',
        serviceHistoryMakeModel: '',
        serviceHistoryResults: [],
        serviceHistoryLoading: false,
        serviceHistoryError: '',
        serviceHistoryHasSearched: false,

        // Parts request state
        partsSearchQuery: '',
        techNotes: '',
        defectList: '',
        activePartsTab: 'request',
        customerResponse: '',
        approvedParts: '',
        selectedTechnician: '',
        signatureData: '',
        collapseOpen: false,

        // Inspection checklist state (Checked-In jobs only)
        checklist: null,
        checklistOpen: false,
        inspectionPhotos: null,

        // Admin state
        adminClicks: 0,
        adminTimeout: null,

        // Auto-refresh
        autoRefreshInterval: null,

        // Data population flag (prevents infinite loop)
        isPopulatingData: false,

        // Pending display update timeout
        pendingDisplayUpdate: null,

        //  NEW: Track if data has been loaded for current reg and navigation source
        dataLoadedForReg: null,
        cameFromWorkDone: false,

        //  NEW: Track which Requested Parts row (if any) is currently in inline-edit mode
        editingCartIndex: null
    };
    // Category display configuration
    const categoryConfig = {
        'Body & Exterior': { icon: '🚗', color: 'bg-indigo' },
        'Brake System': { icon: '🛑', color: 'bg-orange' },
        'Cooling System': { icon: '❄️', color: 'bg-cyan' },
        'Electrical & Lighting': { icon: '💡', color: 'bg-yellow' },
        'Engine Components': { icon: '⚙️', color: 'bg-red' },
        'Exhaust System': { icon: '💨', color: 'bg-gray' },
        'Filters & Fluids': { icon: '🔍', color: 'bg-green' },
        'Suspension & Steering': { icon: '🔧', color: 'bg-blue' },
        'Transmission': { icon: '⚡', color: 'bg-purple' }
    };

    // ── Toast helper (add this once at the top of your IIFE) ─────────────────────
    function showToast(message, type = 'error', duration = 4000) {
        // Remove any existing toast
        const existing = document.getElementById('toast-notification');
        if (existing) existing.remove();

        const colors = {
            error:   { bg: '#d32f2f', icon: '✕' },
            success: { bg: '#388e3c', icon: '✓' },
            warning: { bg: '#f57c00', icon: '⚠' },
            info:    { bg: '#1976d2', icon: 'ℹ' },
        };

        const { bg, icon } = colors[type] || colors.info;

        const toast = document.createElement('div');
        toast.id = 'toast-notification';
        toast.style.cssText = `
        position: fixed;
        bottom: 24px;
        left: 50%;
        transform: translateX(-50%);
        background-color: ${bg};
        color: white;
        padding: 12px 20px;
        border-radius: 4px;
        font-size: 14px;
        font-family: Roboto, Arial, sans-serif;
        display: flex;
        align-items: center;
        gap: 10px;
        box-shadow: 0 3px 6px rgba(0,0,0,0.3);
        z-index: 9999;
        max-width: 400px;
        opacity: 0;
        transition: opacity 0.3s ease;
    `;
        toast.innerHTML = `<span style="font-weight:bold;">${icon}</span><span>${message}</span>`;

        document.body.appendChild(toast);

        // Fade in
        requestAnimationFrame(() => { toast.style.opacity = '1'; });

        // Fade out and remove after duration
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, duration);
    }
    // ===========================
    // UTILITY FUNCTIONS
    // ===========================

    function sanitizeHTML(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    function debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    function categorize(part) {
        return part.category ? part.category.toLowerCase().replace(/\s+/g, '-') : 'other';
    }

    // ===========================
    // CUSTOM ALERT/CONFIRM
    // ===========================

    function customAlert(message, title = 'BMA Auto Express') {
        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.className = 'custom-alert-overlay';

            overlay.innerHTML = `
                <div class="custom-alert-box">
                    <div class="custom-alert-title">
                        ${sanitizeHTML(title)}
                    </div>
                    <div class="custom-alert-message">${sanitizeHTML(message)}</div>
                    <button class="custom-alert-button">OK</button>
                </div>
            `;

            document.body.appendChild(overlay);

            const button = overlay.querySelector('.custom-alert-button');
            const closeAlert = () => {
                overlay.remove();
                resolve();
            };

            button.onclick = closeAlert;
            overlay.onclick = (e) => {
                if (e.target === overlay) closeAlert();
            };

            setTimeout(() => button.focus(), 100);
        });
    }

    function customConfirm(message, title = 'Confirm Action') {
        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.className = 'custom-alert-overlay';

            overlay.innerHTML = `
                <div class="custom-alert-box">
                    <div class="custom-alert-title">
                        ${sanitizeHTML(title)}
                    </div>
                    <div class="custom-alert-message">${sanitizeHTML(message)}</div>
                    <div style="display:flex; gap:1rem;">
                        <button class="custom-alert-button" style="background:#64748b;" data-action="cancel">Cancel</button>
                        <button class="custom-alert-button" data-action="confirm">Confirm</button>
                    </div>
                </div>
            `;

            document.body.appendChild(overlay);

            const handleClick = (confirmed) => {
                overlay.remove();
                resolve(confirmed);
            };

            overlay.querySelector('[data-action="confirm"]').onclick = () => handleClick(true);
            overlay.querySelector('[data-action="cancel"]').onclick = () => handleClick(false);
            overlay.onclick = (e) => {
                if (e.target === overlay) handleClick(false);
            };
        });
    }

    // ===========================
    // SIGNATURE PAD CLASS
    // ===========================

    class SignaturePad {
        constructor(canvasId) {
            this.canvas = document.getElementById(canvasId);
            if (!this.canvas) {
                console.error('Canvas not found:', canvasId);
                return;
            }
            this.ctx = this.canvas.getContext('2d');
            this.isSigned = false;
            this.isDrawing = false;
            this.lastX = 0;
            this.lastY = 0;

            this.resize();

            this.init();
        }

        resize() {
            const rect = this.canvas.getBoundingClientRect();
            if (!rect.width) return;
            this.canvas.width = rect.width;
            this.canvas.height = 200;

            // Fill canvas with white background
            this.ctx.fillStyle = '#ffffff';
            this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);

            if (this.isSigned && state.signatureData) {
                const img = new Image();
                img.onload = () => {
                    this.ctx.drawImage(img, 0, 0, this.canvas.width, this.canvas.height);
                };
                img.src = state.signatureData;
            }
        }

        init() {

            // Mouse events
            this.canvas.addEventListener('mousedown', (e) => {
                e.preventDefault();
                this.startDrawing(e);
            });
            this.canvas.addEventListener('mousemove', (e) => {
                e.preventDefault();
                this.draw(e);
            });
            this.canvas.addEventListener('mouseup', (e) => {
                e.preventDefault();
                this.stopDrawing();
            });
            this.canvas.addEventListener('mouseout', (e) => {
                e.preventDefault();
                this.stopDrawing();
            });

            // Touch events - FIXED
            this.canvas.addEventListener('touchstart', (e) => {
                e.preventDefault();
                this.startDrawing(e);
            }, { passive: false });

            this.canvas.addEventListener('touchmove', (e) => {
                e.preventDefault();
                this.draw(e);
            }, { passive: false });

            this.canvas.addEventListener('touchend', (e) => {
                e.preventDefault();
                this.stopDrawing();
            }, { passive: false });

            this.canvas.addEventListener('touchcancel', (e) => {
                e.preventDefault();
                this.stopDrawing();
            }, { passive: false });

        }

        startDrawing(event) {
            this.isDrawing = true;
            const pos = this.getMousePos(event);
            this.lastX = pos.x;
            this.lastY = pos.y;

            // Draw a small dot at the starting point
            this.ctx.beginPath();
            this.ctx.arc(pos.x, pos.y, 1, 0, Math.PI * 2);
            this.ctx.fillStyle = '#06b6d4';
            this.ctx.fill();

        }

        draw(event) {
            if (!this.isDrawing) return;

            event.preventDefault();
            const pos = this.getMousePos(event);

            this.ctx.beginPath();
            this.ctx.moveTo(this.lastX, this.lastY);
            this.ctx.lineTo(pos.x, pos.y);
            this.ctx.strokeStyle = '#06b6d4';
            this.ctx.lineWidth = 2;
            this.ctx.lineCap = 'round';
            this.ctx.lineJoin = 'round';
            this.ctx.stroke();

            this.lastX = pos.x;
            this.lastY = pos.y;
            this.isSigned = true;

        }

        stopDrawing() {
            if (this.isDrawing) {
                this.isDrawing = false;
                if (this.isSigned) {
                    state.signatureData = this.getSignatureData();
                }

            }
        }

        getMousePos(event) {
            const rect = this.canvas.getBoundingClientRect();
            let x, y;

            if (event.touches && event.touches.length > 0) {
                x = event.touches[0].clientX - rect.left;
                y = event.touches[0].clientY - rect.top;
            } else {
                x = event.clientX - rect.left;
                y = event.clientY - rect.top;
            }

            return { x, y };
        }

        clear() {
            this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
            // Refill with white background
            this.ctx.fillStyle = '#ffffff';
            this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
            this.isSigned = false;

        }

        getSignatureData() {
            if (this.isSigned) {
                return this.canvas.toDataURL('image/png');
            }
            return '';
        }
    }

    let signaturePadInstance = null;

    function initSignaturePad() {
        // Use requestAnimationFrame for better timing
        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                const canvas = document.getElementById('signature-canvas');
                if (!canvas) {
                    console.error('Signature canvas not found');
                    return;
                }

                if (!signaturePadInstance || signaturePadInstance.canvas !== canvas) {
                    signaturePadInstance = new SignaturePad('signature-canvas');
                } else {
                    signaturePadInstance.resize();
                }

                if (state.signatureData && signaturePadInstance) {
                    const img = new Image();
                    img.onload = () => {
                        signaturePadInstance.ctx.drawImage(
                            img,
                            0,
                            0,
                            signaturePadInstance.canvas.width,
                            signaturePadInstance.canvas.height
                        );
                        signaturePadInstance.isSigned = true;
                    };
                    img.src = state.signatureData;
                }

            });
        });
    }

    function clearSignature() {
        if (signaturePadInstance) {
            signaturePadInstance.clear();
            state.signatureData = '';
        } else {
            console.warn('Signature pad instance not found');
        }
    }

    function getSignatureData() {
        if (signaturePadInstance && signaturePadInstance.isSigned) {
            state.signatureData = signaturePadInstance.getSignatureData();
            return state.signatureData;
        }
        return '';
    }

    // ===========================
    // NAVIGATION MANAGEMENT
    // ===========================

    function pushNavigation(view, newState = {}) {
        if (state.currentView === view) return;

        // Persist signature before leaving the request parts view
        getSignatureData();

        if (state.serviceHistoryOpen) {
            resetServiceHistoryState();
        }

        state.navigationHistory.push({
            view: state.currentView,
            state: {
                selectedCategory: state.selectedCategory,
                activeReg: state.activeReg,
                activePartsTab: state.activePartsTab,
                partsSearchQuery: state.partsSearchQuery
            }
        });

        state.currentView = view;
        if (newState.selectedCategory !== undefined) state.selectedCategory = newState.selectedCategory;
        if (newState.activeReg !== undefined) state.activeReg = newState.activeReg;
        if (newState.activePartsTab !== undefined) state.activePartsTab = newState.activePartsTab;
        if (newState.partsSearchQuery !== undefined) state.partsSearchQuery = newState.partsSearchQuery;

        render();
    }

    function popNavigation() {
        if (state.navigationHistory.length === 0) {
            goToHome();
            return;
        }

        const previous = state.navigationHistory.pop();
        state.currentView = previous.view;
        state.selectedCategory = previous.state.selectedCategory;
        state.activeReg = previous.state.activeReg;
        state.activePartsTab = previous.state.activePartsTab;
        state.partsSearchQuery = previous.state.partsSearchQuery;
        state.cart=[];
        render();
    }

    function clearNavigationHistory() {
        state.navigationHistory = [];
    }

    // ===========================
    // DATA LOADING
    // ===========================

    const BOOTSTRAP_CACHE_KEY = 'bma_selfservice_bootstrap_v1';

    function applyPartsTaxonomy(serverData) {
        if (!Array.isArray(serverData)) return;
        state.parts = serverData.map(item => ({
            name: item.Name,
            category: item.Category,
            partNo: item.PartNo || item.Name
        }));
        const uniqueCategories = [...new Set(serverData.map(item => item.Category))];
        state.categories = uniqueCategories.map(catName => {
            const config = categoryConfig[catName] || { icon: '📦', color: 'bg-gray' };
            return {
                id: catName.toLowerCase().replace(/\s+/g, '-'),
                name: catName,
                icon: config.icon,
                color: config.color
            };
        });
    }

    function applyJobcardsByStatus(jobcardsData) {
        if (!Array.isArray(jobcardsData)) return;
        state.activeServices = jobcardsData.map(card => ({
            no:          card.id,
            date:        card.ReceivedDate,
            tech:        card.Technician,
            jobcardref:  card.JobCardRef,
            instruction: card.Instruction,
            workDone:    card.workDone || '',
            status:      card.status === 'Checked In'     ? 'Checked-In'     :
                card.status === 'Create Quote'  ? 'Create Quote'  :
                card.status === 'Confirm Quote' ? 'Confirm Quote' :
                card.status === 'In Service'    ? 'In-Service'    :
                card.status
        }));
    }

    function applyBootstrapPayload(boot) {
        if (!boot || typeof boot !== 'object') return false;
        applyPartsTaxonomy(boot.parts_taxonomy);
        applyJobcardsByStatus(boot.jobcards_by_status);
        state.technicians = Array.isArray(boot.technicians) ? boot.technicians : [];
        return true;
    }

    function saveBootstrapCache(boot) {
        try {
            if (boot && typeof boot === 'object') {
                window.sessionStorage.setItem(BOOTSTRAP_CACHE_KEY, JSON.stringify(boot));
            }
        } catch (_err) {
            // Ignore storage quota / private mode errors
        }
    }

    function readBootstrapCache() {
        try {
            const raw = window.sessionStorage.getItem(BOOTSTRAP_CACHE_KEY);
            return raw ? JSON.parse(raw) : null;
        } catch (_err) {
            return null;
        }
    }

    function startBackgroundSync() {
        if (state.autoRefreshInterval) {
            clearInterval(state.autoRefreshInterval);
        }
        state.autoRefreshInterval = setInterval(async () => {
            if (state.currentView === 'home') {
                await loadActiveServices();
                if (!state.serviceHistoryOpen) {
                    render();
                }
            }
        }, 60000);

        if (window.bmaRealtime && typeof window.bmaRealtime.subscribe === 'function') {
            const refreshHomeLive = async () => {
                await loadActiveServices();
                if (state.currentView === 'home' && !state.serviceHistoryOpen) {
                    render();
                }
            };
            window.bmaRealtime.subscribe('jobcards', refreshHomeLive);
            window.bmaRealtime.subscribe('technician_portal', refreshHomeLive);
        }
    }

    async function init() {
        try {
            setupListeners();

            // 1. Zero-RPC instant path when Launcher preloaded SelfService bootstrap in 1 login call
            const preloaded = window._bmaSelfServiceBootstrap;
            if (preloaded && typeof preloaded === 'object') {
                window._bmaSelfServiceBootstrap = null;
                applyBootstrapPayload(preloaded);
                saveBootstrapCache(preloaded);
                render();
                startBackgroundSync();
                return;
            }

            // 2. Warm reload fast paint (<3ms) from sessionStorage before silent single-RPC refresh
            const cachedBoot = readBootstrapCache();
            if (cachedBoot) {
                applyBootstrapPayload(cachedBoot);
            }
            render();

            const freshBoot = await anvil.call(mainContent, 'get_self_service_bootstrap');
            if (applyBootstrapPayload(freshBoot)) {
                saveBootstrapCache(freshBoot);
            } else {
                await Promise.all([
                    loadCarPartCategories(),
                    loadActiveServices(),
                    loadTechnicians()
                ]);
            }
            render();
            startBackgroundSync();

        } catch (e) { 
            console.error("Initialization Error:", e);
            if (e && e.args) {
                console.error("Python args:", e.args);
            }
            await customAlert(
                'Failed to initialize application. Please refresh the page.',
                'Initialization Error'
            );
        }
    }

    async function loadCarPartCategories(){
        try {
            const serverData = await anvil.call(mainContent, 'getCarPartNamesAndCategory');

            if (!Array.isArray(serverData)) {
                throw new Error("Server did not return a list. Check server logs.");
            }

            applyPartsTaxonomy(serverData);
        } catch (e) { 
            console.error("Car Part Categorization Error:", e);
            if (e && e.args) {
                console.error("Python args:", e.args);
            }
            await customAlert(
                'Failed to load car part categories. Please refresh the page.',
                'Car Part Categorization Error'
            );
        }

    }
    async function loadActiveServices() {
        try {
            const jobcardsData = await anvil.call(mainContent, 'get_technician_jobcards_by_status');
            if (!Array.isArray(jobcardsData)) {
                throw new Error('Invalid data format received');
            }
            applyJobcardsByStatus(jobcardsData);
        } catch (error) {
            console.error('Error loading active services:', error);
            state.activeServices = [];
            if (state.currentView === 'home') {
                // ── Replaced customAlert with toast ──────────────────────────────
                showToast('Failed to load services. Please ensure the server is running.', 'error');
            }
        }
    }

    async function loadTechnicians() {
        try {
            const techData = await anvil.call(mainContent, 'get_technicians_list');
            state.technicians = techData || [];
        } catch (error) {
            console.error('Error loading technicians:', error);
            state.technicians = [];
        }
    }

    // ===========================
    // RENDER FUNCTIONS
    // ===========================

    function render() {
        const showBackBtn = state.navigationHistory.length > 0 && 
            state.currentView !== 'home' && 
            state.currentView !== 'success' && 
            state.currentView !== 'admin';

        backBtn.classList.toggle('hidden', !showBackBtn);

        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
        cartCount.innerText = Math.round(totalQuantity);
        cartCount.classList.toggle('hidden', state.cart.length === 0 || 
                                   state.currentView === 'success' || 
                                   state.currentView === 'workDone');

        updateBreadcrumbs();

        switch (state.currentView) {
            case 'home':
                renderHome();
                break;
            case 'Request Parts':
                renderRequestParts();
                break;
            case 'category':
                renderCategory();
                break;
            case 'search':
                renderSearch();
                break;
            case 'checkout':
                renderCheckout();
                break;
            case 'success':
                renderSuccess();
                break;
            case 'admin':
                renderAdmin();
                break;
            case 'workDone':
                renderWorkDone();
                break;
            default:
                renderHome();
        }

        applyInspectionPhotoPreviews();
        window.scrollTo({ top: 0, behavior: 'instant' });
        lucide.createIcons();
    }

    function renderHome() {
        const filtered = state.activeServices.filter(s => {
            const matchesStatus = state.currentStatusFilter === 'all' ? 
                (s.status !== 'Completed') : 
                (s.status === state.currentStatusFilter);

            // Enhanced search - similar to modal parts search
            if (!state.serviceSearchQuery.trim()) {
                return matchesStatus;
            }

            const searchTerm = state.serviceSearchQuery.toLowerCase();
            const matchesSearch = 
                s.jobcardref.toLowerCase().includes(searchTerm) || 
                s.tech.toLowerCase().includes(searchTerm) ||
                (s.instruction && s.instruction.toLowerCase().includes(searchTerm)) ||
                (s.date && s.date.toLowerCase().includes(searchTerm)) ||
                (s.status && s.status.toLowerCase().includes(searchTerm));

            return matchesStatus && matchesSearch;
        });

        const totalServices = state.activeServices.length;
        const checkedInCount = state.activeServices.filter(s => s.status === 'Checked-In').length;
        const createQuoteCount = state.activeServices.filter(s => s.status === 'Create Quote').length;
        const confirmQuoteCount = state.activeServices.filter(s => s.status === 'Confirm Quote').length;
        const inServiceCount = state.activeServices.filter(s => s.status === 'In-Service').length;

        mainContent.innerHTML = `
        <div class="hero-section">
            <h1 class="hero-title">BMA AUTO EXPRESS</h1>
            <p class="hero-subtitle">A comprehensive, operational, and centralized hub for technical excellence.</p>
            
            <div class="status-badges">
                <span class="badge badge-premium">Comprehensive</span>
                <span class="badge badge-fast">Operational</span>
                <span class="badge badge-service">Centralized</span>
            </div>
        </div>

        <div class="service-card-grid">
            <div class="service-card">
                <div class="service-icon">🔧</div>
                <div>
                    <div class="service-card-title">Total Services</div>
                    <div class="service-card-subtitle">All active services</div>
                    <div class="service-stat">${totalServices}</div>
                </div>
            </div>
            
            <div class="service-card">
                <div class="service-icon" style="background: linear-gradient(135deg, #facc15 0%, #eab308 100%);">⏳</div>
                <div>
                    <div class="service-card-title">Checked In</div>
                    <div class="service-card-subtitle">Awaiting service</div>
                    <div class="service-stat">${checkedInCount}</div>
                </div>
            </div>
            
            <div class="service-card">
                <div class="service-icon" style="background: linear-gradient(135deg, #f97316 0%, #ea580c 100%);">📝</div>
                <div>
                    <div class="service-card-title">Create Quote</div>
                    <div class="service-card-subtitle">Awaiting quotation</div>
                    <div class="service-stat">${createQuoteCount}</div>
                </div>
            </div>
            
            <div class="service-card">
                <div class="service-icon" style="background: linear-gradient(135deg, #a855f7 0%, #7c3aed 100%);">✅</div>
                <div>
                    <div class="service-card-title">Confirm Quote</div>
                    <div class="service-card-subtitle">Awaiting confirmation</div>
                    <div class="service-stat">${confirmQuoteCount}</div>
                </div>
            </div>
            
            <div class="service-card">
                <div class="service-icon" style="background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%);">🔨</div>
                <div>
                    <div class="service-card-title">In Service</div>
                    <div class="service-card-subtitle">Currently working</div>
                    <div class="service-stat">${inServiceCount}</div>
                </div>
            </div>
            
        </div>
        
        <div style="display:flex; justify-content:space-between; align-items:center; gap:1rem; margin-bottom:2rem; flex-wrap:wrap;">
            <div class="service-status-filters">
                <button class="btn-status ${!state.serviceHistoryOpen && state.currentStatusFilter === 'Checked-In' ? 'active-filter' : ''}" onclick="filterByStatus('Checked-In')">Checked-In</button>
                <button class="btn-status ${!state.serviceHistoryOpen && state.currentStatusFilter === 'Create Quote' ? 'active-filter' : ''}" onclick="filterByStatus('Create Quote')">Create Quote</button>
                <button class="btn-status ${!state.serviceHistoryOpen && state.currentStatusFilter === 'Confirm Quote' ? 'active-filter' : ''}" onclick="filterByStatus('Confirm Quote')">Confirm Quote</button>
                <button class="btn-status ${!state.serviceHistoryOpen && state.currentStatusFilter === 'In-Service' ? 'active-filter' : ''}" onclick="filterByStatus('In-Service')">In-Service</button>
                <button id="service-history-btn" class="btn-status btn-service-history ${state.serviceHistoryOpen ? 'active-filter' : ''}" onclick="openServiceHistory()">Service History</button>
            </div>
            
            ${state.serviceHistoryOpen ? '' : `
            <div style="position:relative; flex:1; max-width:400px; min-width:300px;">
                <input type="text" id="service-search" class="search-input" placeholder="Search by JobCard, Technician, Status..." value="${sanitizeHTML(state.serviceSearchQuery)}" style="font-size:1.5rem; padding:1rem 1rem 1rem 3.5rem; width:100%;">
                <span style="position:absolute; left:1rem; top:1.2rem; color:#94a3b8;">🔍</span>
            </div>
            `}
        </div>

        ${state.serviceHistoryOpen ? renderServiceHistoryPanel() : `
        <div class="service-table-container">
            <table class="kiosk-table">
                <thead><tr><th>No</th><th>Received</th><th>Technician</th><th>JobCard Ref</th><th>Instruction</th><th>Status</th><th>Action</th></tr></thead>
                <tbody>
                    ${filtered.map(s => `
                        <tr>
                            <td data-label="No">${s.no}</td>
                            <td data-label="Received">${sanitizeHTML(s.date)}</td>
                            <td data-label="Technician"><strong>${sanitizeHTML(s.tech)}</strong></td>
                            <td data-label="JobCard Ref" style="color:#facc15; font-weight:bold;">${sanitizeHTML(s.jobcardref)}</td>
                            <td data-label="Instruction">
                                <ul style="margin:0; padding-left:1.2em;">
                                    ${s.instruction.split('\n').map(line => `<li>${sanitizeHTML(line)}</li>`).join('')}
                                </ul>
                            </td>
                            <td data-label="Status"><span class="status-badge ${s.status === 'In-Service' ? 'status-in-service' : s.status === 'Create Quote' ? 'status-create-quote' : s.status === 'Confirm Quote' ? 'status-confirm-quote' : s.status === 'Completed' ? 'status-completed' : 'status-checked-in'}">${s.status}</span></td>
                            <td data-label="Action">
                                ${s.status === 'Completed' ? '✅ Finished' : s.status === 'In-Service' ? `
                                    <button onclick="openWorkDone('${sanitizeHTML(s.jobcardref)}')" class="btn-work-done">Work Done</button>
                                ` : `
                                    <button onclick="openParts('${sanitizeHTML(s.jobcardref)}')" class="btn-issue-parts">Review</button>
                                `}
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
        `}
    `;

        if (state.serviceHistoryOpen) {
            attachServiceHistoryListeners();
        } else {
            const sInput = document.getElementById('service-search');
            if (sInput) {
                const debouncedSearch = debounce((value) => {
                    state.serviceSearchQuery = value;
                    updateServiceTable();
                }, 300);

                sInput.oninput = (e) => {
                    debouncedSearch(e.target.value);
                };

                sInput.onkeydown = (e) => {
                    if (e.key === 'Enter') {
                        state.serviceSearchQuery = e.target.value;
                        updateServiceTable();
                    }
                };

                sInput.onclick = (e) => e.target.focus();
            }
        }
    }

    function normalizeServiceHistoryReg(reg) {
        return String(reg || '').trim().replace(/[\s-]+/g, '').toUpperCase();
    }

    function resetServiceHistoryState() {
        closeServiceHistoryInspection();
        state.serviceHistoryOpen = false;
        state.serviceHistoryQuery = '';
        state.serviceHistoryLastSearched = '';
        state.serviceHistoryMakeModel = '';
        state.serviceHistoryResults = [];
        state.serviceHistoryLoading = false;
        state.serviceHistoryError = '';
        state.serviceHistoryHasSearched = false;
    }

    function getServiceHistoryStatusClass(status) {
        const s = String(status || '').toLowerCase();
        if (s === 'in service' || s === 'in-service') return 'status-in-service';
        if (s === 'create quote') return 'status-create-quote';
        if (s === 'confirm quote') return 'status-confirm-quote';
        if (s === 'checked in' || s === 'checked-in') return 'status-checked-in';
        return 'status-completed';
    }

    function formatHistoryMultiline(text) {
        const cleaned = String(text || '').trim();
        if (!cleaned) return '<span class="sh-empty-cell">—</span>';
        const lines = cleaned.split('\n').map(l => l.trim()).filter(Boolean);
        if (lines.length === 1) {
            return `<span>${sanitizeHTML(lines[0])}</span>`;
        }
        return `<ul class="sh-cell-list">${lines.map(l => `<li>${sanitizeHTML(l)}</li>`).join('')}</ul>`;
    }

    function formatHistoryParts(parts) {
        if (!Array.isArray(parts) || parts.length === 0) {
            return '<span class="sh-empty-cell">—</span>';
        }
        return `<ul class="sh-parts-list">${parts.map(p => {
            const item = sanitizeHTML(p.item || '');
            const partNo = p.part_no ? ` <span class="sh-part-no">[${sanitizeHTML(p.part_no)}]</span>` : '';
            const qty = p.quantity !== undefined && p.quantity !== '' ? ` <span class="sh-part-qty">&times; ${sanitizeHTML(String(p.quantity))}</span>` : '';
            return `<li>${item}${partNo}${qty}</li>`;
        }).join('')}</ul>`;
    }

    function renderServiceHistoryPanel() {
        let bodyHTML = '';

        if (state.serviceHistoryLoading) {
            bodyHTML = `
                <div class="sh-state-box">
                    <p>Searching service history for <strong>${sanitizeHTML(state.serviceHistoryLastSearched || state.serviceHistoryQuery)}</strong>...</p>
                </div>
            `;
        } else if (state.serviceHistoryError) {
            bodyHTML = `
                <div class="sh-state-box sh-state-error">
                    <p>${sanitizeHTML(state.serviceHistoryError)}</p>
                </div>
            `;
        } else if (!state.serviceHistoryHasSearched) {
            bodyHTML = `
                <div class="sh-state-box">
                    <p>Enter an exact vehicle registration number above and click <strong>Search</strong> to view its service history.</p>
                </div>
            `;
        } else if (state.serviceHistoryResults.length === 0) {
            bodyHTML = `
                <div class="sh-state-box">
                    <p>No service history found for registration <strong>${sanitizeHTML(state.serviceHistoryLastSearched)}</strong>.</p>
                </div>
            `;
        } else {
            const makeModelBadge = state.serviceHistoryMakeModel
                ? `<span class="sh-meta-pill">${sanitizeHTML(state.serviceHistoryMakeModel)}</span>`
                : '';
            bodyHTML = `
                <div class="sh-summary-bar">
                    <div class="sh-summary-left">
                        <span class="sh-reg-pill">${sanitizeHTML(state.serviceHistoryLastSearched)}</span>
                        ${makeModelBadge}
                    </div>
                    <div class="sh-summary-right">
                        <span class="sh-count-pill">${state.serviceHistoryResults.length} ${state.serviceHistoryResults.length === 1 ? 'Visit' : 'Visits'}</span>
                    </div>
                </div>
                <div class="service-table-container sh-table-wrap">
                    <table class="kiosk-table service-history-table">
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>JobCard &amp; Status</th>
                                <th>Technician</th>
                                <th>Mileage</th>
                                <th>Client Instructions</th>
                                <th>Defects &amp; Notes</th>
                                <th>Work Done</th>
                                <th>Parts &amp; Services</th>
                                <th>Inspection</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${state.serviceHistoryResults.map(rec => {
                                const visitMileage = (rec.mileage !== '' && rec.mileage !== null && rec.mileage !== undefined)
                                    ? `${sanitizeHTML(String(rec.mileage))} km`
                                    : '<span class="sh-empty-cell">—</span>';
                                const nextMileage = rec.next_service_mileage
                                    ? `<div class="sh-next-mileage">Next: <strong>${sanitizeHTML(String(rec.next_service_mileage))} km</strong></div>`
                                    : '<div class="sh-next-mileage sh-empty-cell">Next: —</div>';
                                const defectsParts = [];
                                if (rec.defects) {
                                    defectsParts.push(`<div class="sh-subblock"><span class="sh-sublabel">Defects:</span> ${formatHistoryMultiline(rec.defects)}</div>`);
                                }
                                if (rec.notes) {
                                    defectsParts.push(`<div class="sh-subblock"><span class="sh-sublabel">Notes:</span> ${formatHistoryMultiline(rec.notes)}</div>`);
                                }
                                const defectsAndNotesHTML = defectsParts.length
                                    ? defectsParts.join('')
                                    : '<span class="sh-empty-cell">—</span>';
                                const inspectionCell = rec.has_inspection
                                    ? `<button type="button" class="btn-view-inspection" onclick="openServiceHistoryInspection(${Number(rec.jobcard_id)}, '${sanitizeHTML(rec.jobcard_ref)}')">View Inspection</button>`
                                    : '<span class="sh-empty-cell">—</span>';

                                return `
                                    <tr>
                                        <td data-label="Date">${sanitizeHTML(rec.date || '—')}</td>
                                        <td data-label="JobCard & Status">
                                            <div class="sh-jobcard-ref">${sanitizeHTML(rec.jobcard_ref || '—')}</div>
                                            <span class="status-badge sh-status-badge ${getServiceHistoryStatusClass(rec.status)}">${sanitizeHTML(rec.status || 'Historical')}</span>
                                        </td>
                                        <td data-label="Technician">${rec.technician ? `<strong>${sanitizeHTML(rec.technician)}</strong>` : '<span class="sh-empty-cell">—</span>'}</td>
                                        <td data-label="Mileage">
                                            <div class="sh-visit-mileage">${visitMileage}</div>
                                            ${nextMileage}
                                        </td>
                                        <td data-label="Client Instructions">${formatHistoryMultiline(rec.client_instruction)}</td>
                                        <td data-label="Defects & Notes">${defectsAndNotesHTML}</td>
                                        <td data-label="Work Done">${formatHistoryMultiline(rec.work_done)}</td>
                                        <td data-label="Parts & Services">${formatHistoryParts(rec.parts_and_services)}</td>
                                        <td data-label="Inspection">${inspectionCell}</td>
                                    </tr>
                                `;
                            }).join('')}
                        </tbody>
                    </table>
                </div>
            `;
        }

        return `
            <section id="service-history-panel" class="service-history-panel" aria-label="Vehicle Service History">
                <div class="service-history-search-bar">
                    <div class="sh-input-wrap">
                        <input
                            type="text"
                            id="service-history-reg-input"
                            class="search-input sh-reg-input"
                            placeholder="Enter exact vehicle reg(e.g. KZA 234S)"
                            value="${sanitizeHTML(state.serviceHistoryQuery)}"
                            autocomplete="off"
                            aria-label="Exact vehicle registration number"
                        />
                    </div>
                    <button
                        type="button"
                        id="service-history-search-btn"
                        class="btn-status sh-search-btn"
                        ${state.serviceHistoryLoading ? 'disabled' : ''}
                    >
                        ${state.serviceHistoryLoading ? 'Searching...' : 'Search'}
                    </button>
                </div>
                <div id="service-history-results-container">
                    ${bodyHTML}
                </div>
            </section>
        `;
    }

    function attachServiceHistoryListeners() {
        const regInput = document.getElementById('service-history-reg-input');
        const searchBtn = document.getElementById('service-history-search-btn');

        if (regInput) {
            regInput.oninput = (e) => {
                state.serviceHistoryQuery = e.target.value;
            };
            regInput.onkeydown = (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    searchServiceHistory();
                }
            };
        }

        if (searchBtn) {
            searchBtn.onclick = () => {
                searchServiceHistory();
            };
        }
    }

    function refreshServiceHistoryPanel() {
        const existing = document.getElementById('service-history-panel');
        if (!existing) {
            render();
            return;
        }
        const wrapper = document.createElement('div');
        wrapper.innerHTML = renderServiceHistoryPanel().trim();
        existing.replaceWith(wrapper.firstElementChild);
        attachServiceHistoryListeners();
        lucide.createIcons();
    }

    async function searchServiceHistory() {
        const regInput = document.getElementById('service-history-reg-input');
        if (regInput) {
            state.serviceHistoryQuery = regInput.value;
        }

        const displayReg = String(state.serviceHistoryQuery || '').trim().toUpperCase();
        const normalized = normalizeServiceHistoryReg(displayReg);
        if (!normalized) {
            showToast('Please enter an exact vehicle registration number.', 'warning');
            if (regInput) regInput.focus();
            return;
        }

        state.serviceHistoryLoading = true;
        state.serviceHistoryError = '';
        state.serviceHistoryLastSearched = displayReg;
        refreshServiceHistoryPanel();

        try {
            const response = await anvil.call(mainContent, 'getServiceHistory', state.serviceHistoryQuery);
            state.serviceHistoryLastSearched = displayReg || ((response && response.reg_no) ? response.reg_no : normalized);
            state.serviceHistoryMakeModel = (response && response.make_and_model) ? response.make_and_model : '';
            state.serviceHistoryResults = (response && Array.isArray(response.records)) ? response.records : [];
            state.serviceHistoryHasSearched = true;
            state.serviceHistoryError = '';
        } catch (error) {
            console.error('Error loading service history:', error);
            state.serviceHistoryResults = [];
            state.serviceHistoryMakeModel = '';
            state.serviceHistoryHasSearched = true;
            state.serviceHistoryError = (error && error.message)
                ? error.message
                : 'Failed to load service history. Please try again.';
            showToast('Failed to load vehicle service history.', 'error');
        } finally {
            state.serviceHistoryLoading = false;
            refreshServiceHistoryPanel();
        }
    }

    function closeServiceHistoryInspection() {
        const existing = document.getElementById('sh-inspection-modal');
        if (existing) existing.remove();
        document.removeEventListener('keydown', handleServiceHistoryModalKeydown);
    }

    function handleServiceHistoryModalKeydown(e) {
        if (e.key === 'Escape') {
            closeServiceHistoryInspection();
        }
    }

    function renderInspectionModalContent(data) {
        const photos = (data && data.images) ? data.images : {};
        const checklist = (data && Array.isArray(data.checklist)) ? data.checklist : [];

        const photoLabels = [
            { code: 'image_1', label: 'Inspection Photo 1' },
            { code: 'image_2', label: 'Inspection Photo 2' },
            { code: 'image_3', label: 'Inspection Photo 3' }
        ];
        const availablePhotos = photoLabels.filter(p => photos[p.code]);

        const photosHTML = availablePhotos.length
            ? `
                <div class="sh-modal-section">
                    <h4>Inspection Photos</h4>
                    <div class="sh-photo-grid">
                        ${availablePhotos.map(p => `
                            <figure class="sh-photo-card">
                                <img src="${photos[p.code]}" alt="${sanitizeHTML(p.label)}" loading="lazy" />
                                <figcaption>${sanitizeHTML(p.label)}</figcaption>
                            </figure>
                        `).join('')}
                    </div>
                </div>
            `
            : '';

        let checklistHTML = '';
        if (checklist.length) {
            const grouped = new Map();
            checklist.forEach(item => {
                const title = item.section_title || item.section_code || 'Inspection';
                if (!grouped.has(title)) grouped.set(title, []);
                grouped.get(title).push(item);
            });

            const sections = Array.from(grouped.entries()).map(([sectionTitle, items]) => `
                <div class="sh-cl-section">
                    <div class="sh-cl-section-title">${sanitizeHTML(sectionTitle)}</div>
                    <ul class="sh-cl-list">
                        ${items.map(item => {
                            const fields = Array.isArray(item.fields)
                                ? item.fields.filter(f => f && f.value !== '' && f.value !== null && f.value !== undefined)
                                : [];
                            const fieldsHTML = fields.length
                                ? `<div class="sh-cl-fields">${fields.map(f => {
                                    const label = sanitizeHTML(f.label || f.name || '');
                                    const val = typeof f.value === 'boolean' ? (f.value ? 'Yes' : 'No') : sanitizeHTML(String(f.value));
                                    return `<span class="sh-cl-field-pill"><strong>${label}:</strong> ${val}</span>`;
                                }).join('')}</div>`
                                : '';
                            return `
                                <li class="sh-cl-item">
                                    <span class="sh-cl-status ${item.is_checked ? 'is-checked' : 'is-unchecked'}">${item.is_checked ? '✓' : '○'}</span>
                                    <div class="sh-cl-item-content">
                                        <div>${sanitizeHTML(item.item_description || item.item_code)}</div>
                                        ${fieldsHTML}
                                    </div>
                                </li>
                            `;
                        }).join('')}
                    </ul>
                </div>
            `).join('');

            checklistHTML = `
                <div class="sh-modal-section">
                    <h4>Inspection Checklist Findings</h4>
                    ${sections}
                </div>
            `;
        }

        if (!photosHTML && !checklistHTML) {
            return '<p class="sh-empty-cell">No saved inspection checklist items or photos were found for this visit.</p>';
        }

        return photosHTML + checklistHTML;
    }

    async function openServiceHistoryInspection(jobcardId, jobcardRef) {
        closeServiceHistoryInspection();

        const overlay = document.createElement('div');
        overlay.id = 'sh-inspection-modal';
        overlay.className = 'custom-alert-overlay sh-modal-overlay';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.setAttribute('aria-label', `Inspection details for ${jobcardRef || jobcardId}`);

        overlay.innerHTML = `
            <div class="sh-modal-box">
                <div class="sh-modal-header">
                    <h3>Inspection Details — ${sanitizeHTML(jobcardRef || `#${jobcardId}`)}</h3>
                    <button type="button" class="sh-modal-close" aria-label="Close inspection details" onclick="closeServiceHistoryInspection()">&times;</button>
                </div>
                <div id="sh-modal-body" class="sh-modal-body">
                    <div class="sh-state-box">
                        <div class="sh-spinner" aria-hidden="true"></div>
                        <p>Loading inspection checklist &amp; photos...</p>
                    </div>
                </div>
            </div>
        `;

        overlay.onclick = (e) => {
            if (e.target === overlay) closeServiceHistoryInspection();
        };

        document.body.appendChild(overlay);
        document.addEventListener('keydown', handleServiceHistoryModalKeydown);

        try {
            const data = await anvil.call(mainContent, 'getServiceHistoryInspection', Number(jobcardId));
            const body = document.getElementById('sh-modal-body');
            if (body) {
                body.innerHTML = renderInspectionModalContent(data);
            }
        } catch (error) {
            console.error('Error loading service history inspection:', error);
            const body = document.getElementById('sh-modal-body');
            if (body) {
                body.innerHTML = `<div class="sh-state-box sh-state-error"><p>Failed to load inspection details. Please try again.</p></div>`;
            }
        }
    }

    function updateServiceTable() {
        const filtered = state.activeServices.filter(s => {
            const matchesStatus = state.currentStatusFilter === 'all' ? 
                (s.status !== 'Completed') : 
                (s.status === state.currentStatusFilter);

            // Enhanced search - similar to modal parts search
            if (!state.serviceSearchQuery.trim()) {
                return matchesStatus;
            }

            const searchTerm = state.serviceSearchQuery.toLowerCase();
            const matchesSearch = 
                s.jobcardref.toLowerCase().includes(searchTerm) || 
                s.tech.toLowerCase().includes(searchTerm) ||
                (s.instruction && s.instruction.toLowerCase().includes(searchTerm)) ||
                (s.date && s.date.toLowerCase().includes(searchTerm)) ||
                (s.status && s.status.toLowerCase().includes(searchTerm));

            return matchesStatus && matchesSearch;
        });

        const tbody = document.querySelector('.kiosk-table tbody');
        if (tbody) {
            tbody.innerHTML = filtered.map(s => `
                <tr>
                    <td data-label="No">${s.no}</td>
                    <td data-label="Received">${sanitizeHTML(s.date)}</td>
                    <td data-label="Technician"><strong>${sanitizeHTML(s.tech)}</strong></td>
                    <td data-label="JobCard Ref" style="color:#facc15; font-weight:bold;">${sanitizeHTML(s.jobcardref)}</td>
                    <td data-label="Instruction">
                        <ul style="margin:0; padding-left:1.2em;">
                            ${s.instruction.split('\n').map(line => `<li>${sanitizeHTML(line)}</li>`).join('')}
                        </ul>
                    </td>
                    <td data-label="Status"><span class="status-badge ${s.status === 'In-Service' ? 'status-in-service' : s.status === 'Create Quote' ? 'status-create-quote' : s.status === 'Confirm Quote' ? 'status-confirm-quote' : s.status === 'Completed' ? 'status-completed' : 'status-checked-in'}">${s.status}</span></td>
                    <td data-label="Action">
                        ${s.status === 'Completed' ? '✅ Finished' : s.status === 'In-Service' ? `
                            <button onclick="openWorkDone('${sanitizeHTML(s.jobcardref)}')" class="btn-work-done">Work Done</button>
                        ` : `
                            <button onclick="openParts('${sanitizeHTML(s.jobcardref)}')" class="btn-issue-parts">Review</button>
                        `}
                    </td>
                </tr>
            `).join('');
        }
    }

    function renderWorkDone() {
        const service = state.activeServices.find(s => s.jobcardref === state.currentWorkDoneReg);
        if (!service) {
            goToHome();
            return;
        }

        mainContent.innerHTML = `
            <div style="max-width:800px; margin:2rem auto;">
                <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); padding:3rem; border-radius:2rem; border:4px solid rgba(59, 130, 246, 0.5); box-shadow: 0 20px 60px rgba(59, 130, 246, 0.3);">
                    <div style="margin-bottom:2rem;">
                        <h2 style="font-size:2.5rem; margin-bottom:1rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Work Done Report</h2>
                        <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); padding:1.5rem; border-radius:1rem; margin-bottom:2rem; border:2px solid rgba(59, 130, 246, 0.2);">
                            <p style="font-size:1.8rem;"><strong>Registration:</strong> <span style="color:#facc15;">${sanitizeHTML(service.jobcardref)}</span></p>
                            <p style="font-size:1.8rem;"><strong>Technician:</strong> ${sanitizeHTML(service.tech)}</p>
                            <p style="font-size:1.8rem;"><strong>Instruction:</strong> ${sanitizeHTML(service.instruction)}</p>
                        </div>
                    </div>
                    
                    <div style="margin-bottom:2rem;">
                        <label style="display:flex; align-items:center; justify-content:space-between; margin-bottom:1rem; font-size:1.8rem; font-weight:bold; color:#06b6d4;">
                            <span>Describe the work completed:</span>
                            <div style="display:flex; gap:0.5rem;">
                                <span id="work-done-voice-indicator" class="voice-indicator" aria-hidden="true"></span>
                                <button id="work-done-voice-start" type="button" style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem;"><i data-lucide="mic"></i>  </button>
                                <button id="work-done-voice-stop" type="button" disabled style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem; opacity:0.6;"><i data-lucide="mic-off"></i>  </button>
                            </div>
                        </label>
                        <textarea 
                            id="work-done-textarea" 
                            rows="8" 
                            placeholder="Enter detailed description of work performed..."
                            style="width:100%; padding:1.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical;"
                        >${sanitizeHTML(service.workDone || '')}</textarea>
                    </div>

                    <div style="display:flex; gap:1rem; justify-content:flex-end;">
                        <button 
                            onclick="cancelWorkDone()" 
                            style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:1rem 2rem; border-radius:0.8rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease;">
                            Cancel
                        </button>
                        <button 
                            onclick="saveWorkDone()" 
                            style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:1rem 2rem; border-radius:0.8rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease;">
                            <i data-lucide="save" style="width:20px; height:20px; display:inline-block; vertical-align:middle; margin-right:0.5rem;"></i>
                            Save Work Done
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    function renderRequestParts() {
        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);

        mainContent.innerHTML = `
        <h2 style="margin-bottom:2rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Requesting Parts for: <span style="color:#facc15">${sanitizeHTML(state.activeReg)}</span></h2>
        
        <div style="display:flex; gap:1rem; margin-bottom:2rem; background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); padding:1rem; border-radius:1.5rem; border:2px solid rgba(59, 130, 246, 0.2); overflow-x:auto;">
            <button 
                onclick="switchPartsTab('request')" 
                class="parts-tab-btn ${state.activePartsTab === 'request' ? 'active' : ''}"
                style="flex:1; min-width:180px; padding:1.2rem 2rem; border-radius:1rem; font-size:1.8rem; font-weight:bold; cursor:pointer; transition:all 0.3s ease; border:2px solid ${state.activePartsTab === 'request' ? 'rgba(59, 130, 246, 0.5)' : 'transparent'}; background:${state.activePartsTab === 'request' ? 'linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)' : 'transparent'}; color:white;">
                📦 Parts Request
            </button>
            ${!state.cameFromWorkDone ? '' : `
            <button 
                onclick="switchPartsTab('feedback')" 
                class="parts-tab-btn ${state.activePartsTab === 'feedback' ? 'active' : ''}"
                style="flex:1; min-width:180px; padding:1.2rem 2rem; border-radius:1rem; font-size:1.8rem; font-weight:bold; cursor:pointer; transition:all 0.3s ease; border:2px solid ${state.activePartsTab === 'feedback' ? 'rgba(59, 130, 246, 0.5)' : 'transparent'}; background:${state.activePartsTab === 'feedback' ? 'linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)' : 'transparent'}; color:white;">
                💬 Customer Feedback
            </button>
            `}
            ${!state.cameFromWorkDone ? '' : `
            <button 
                onclick="switchPartsTab('workdone')" 
                class="parts-tab-btn ${state.activePartsTab === 'workdone' ? 'active' : ''}"
                style="flex:1; min-width:180px; padding:1.2rem 2rem; border-radius:1rem; font-size:1.8rem; font-weight:bold; cursor:pointer; transition:all 0.3s ease; border:2px solid ${state.activePartsTab === 'workdone' ? 'rgba(59, 130, 246, 0.5)' : 'transparent'}; background:${state.activePartsTab === 'workdone' ? 'linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)' : 'transparent'}; color:white;">
                 Work Done
            </button>
            `}
        </div>
        
        <div id="parts-tab-content">
            ${renderPartsTabContent()}
        </div>
    `;

        applyInspectionPhotoPreviews();

        if (state.activePartsTab === 'request') {
            attachPartsRequestListeners();
        } else if (state.activePartsTab === 'feedback') {
            attachFeedbackListeners();
        } else if (state.activePartsTab === 'workdone') {
            attachWorkDoneListeners();
        }

        if (state.activePartsTab === 'request' && (state.collapseOpen || state.signatureData)) {
            initSignaturePad();
        }
    }

    function renderPartsTabContent() {
        switch (state.activePartsTab) {
            case 'request':
                return renderPartsRequestTab();
            case 'feedback':
                return renderCustomerFeedbackTab();
            case 'workdone':
                return renderWorkDoneTab();
            default:
                return '';
        }
    }

    // ===========================
    // INSPECTION CHECKLIST (Checked-In, Create Quote, Confirm Quote and In-Service jobs)
    // ===========================
    // Each item is an array of parts: a string = label text, an object = inline input.
    // { f: 'key', w: 'sm' | 'md' | 'lg', l: 'label', type?: 'decimal' }
    const CHECKLIST_SECTIONS = [
        {
            id: 'A',
            title: 'A. SAFETY BEFORE LIFT - MANDATORY',
            items: [
                ['Jack + 2 Jack Stands placed - Photo taken to WhatsApp Group'],
                ['Wheel chock placed, handbrake ON, battery disconnected if electrical'],
                ['PPE: Overall, boots, gloves, goggles worn'],
                ['Customer valuables removed & recorded - Form signed']
            ]
        },
        {
            id: 'B',
            title: 'B. CUSTOMER COMPLAINT & DIAGNOSIS (5 mins)',
            items: [
                ['Test drive done - Noise/vibration confirmed? Yes/No:', { f: 'noise', w: 'md', l: 'Noise/vibration confirmed (Yes/No)' }],
                ['ISTA / Diagnostic scan - Fault codes:', { f: 'codes', w: 'md', l: 'Fault codes' }, 'Faults cleared after:', { f: 'cleared', w: 'lg', l: 'Faults cleared after' }]
            ]
        },
        {
            id: 'C',
            title: 'C. ENGINE & OIL SERVICE',
            items: [
                ['Oil level checked - Old oil drained (6.5L F30 / 5.2L E90) - New oil: 5W30/5W40 LL04'],
                ['Oil filter + O-ring replaced - Torque 25Nm'],
                ['Air filter / Cabin filter checked - Replaced if dirty'],
                ['Coolant level / Brake fluid / Power steering / Windscreen wash checked'],
                ['Drive belt, tensioner, coolant hoses - Cracks? Leaks?:', { f: 'belts', w: 'lg', l: 'Drive belt, tensioner, hoses' }],
                ['Battery test: Voltage', { f: 'volts', w: 'sm', l: 'Battery voltage' }, 'CCA', { f: 'cca', w: 'sm', l: 'Battery CCA' }, '- ISTA registration done if new']
            ]
        },
        {
            id: 'D',
            title: 'D. UNDER CARRIAGE - COMMON ISSUES',
            items: [
                ['Front control arms / Bushes / Ball joints - Play?:', { f: 'arms', w: 'lg', l: 'Control arms / bushes / ball joints' }],
                ['Rear diff bush, subframe bushes:', { f: 'reardiff', w: 'lg', l: 'Common E90/F30 failure. Any Issue?' }],
                ['Shock absorbers / Springs - Leaks / Broken:', { f: 'shocks', w: 'lg', l: 'Shock absorbers / springs' }],
                ['Exhaust mounts, heat shields - Rattles:', { f: 'exhaust', w: 'lg', l: 'Exhaust mounts / heat shields' }],
                ['Propshaft guibo / Centre bearing - Vibration?:', { f: 'propshaft', w: 'lg', l: 'Propshaft guibo / centre bearing' }],
                ['Oil leaks: Oil filter housing, sump, rocker cover, turbo feed - Capture Photo if leak:', { f: 'leaks', w: 'lg', l: 'Oil leaks' }]
            ]
        },
        {
            id: 'E',
            title: 'E. BRAKES & SUSPENSION (CRITICAL)',
            items: [
                ['Front pads thickness', { f: 'fpad', w: 'sm', l: 'Front pads thickness (mm)', type: 'decimal' }, 'mm (min 3mm) - Discs', { f: 'fdisc', w: 'sm', l: 'Front discs (mm)', type: 'decimal' }, 'mm - Sensors replaced'],
                ['Rear pads', { f: 'rpad', w: 'sm', l: 'Rear pads (mm)', type: 'decimal' }, 'mm - Discs', { f: 'rdisc', w: 'sm', l: 'Rear discs (mm)', type: 'decimal' }, 'mm - Handbrake shoes check'],
                ['Brake fluid if > 2 years - DOT4 only - Bleeding sequence done'],
                ['Tyres: Pressure F', { f: 'pf', w: 'sm', l: 'Tyre pressure - front', type: 'decimal' }, 'R', { f: 'pr', w: 'sm', l: 'Tyre pressure - rear', type: 'decimal' }, 'Tread', { f: 'tread', w: 'sm', l: 'Tyre tread (mm)', type: 'decimal' }, 'mm - Rotation done - Spare check']
            ]
        }
    ];

    const SERVER_CHECKLIST_COMPONENTS = {
        A1: 'chk_jack',
        A2: 'chk_chock',
        A3: 'chk_ppe',
        A4: 'chk_valuables',
        B1: 'chk_test_drive',
        B2: 'chk_scan',
        C1: 'chk_oil_level',
        C2: 'chk_oil_filter',
        C3: 'chk_air_filter',
        C4: 'chk_coolant',
        C5: 'chk_belt',
        C6: 'chk_battery',
        D1: 'chk_front_arms',
        D2: 'chk_rear_diff',
        D3: 'chk_shocks',
        D4: 'chk_exhaust',
        D5: 'chk_shaft',
        D6: 'chk_oil_leaks',
        E1: 'chk_front_pads',
        E2: 'chk_rear_pads',
        E3: 'chk_brake_fluid',
        E4: 'chk_tyre_pressure'
    };
    const SERVER_CHECKLIST_FIELDS = {
        'B1.noise': 'text_box_test_drive',
        'B2.codes': 'text_box_fault_code',
        'B2.cleared': 'text_box_faults_cleared',
        'C5.belts': 'text_box_cracks',
        'C6.volts': 'text_box_voltage',
        'C6.cca': 'text_box_cca',
        'D1.arms': 'text_box_any_play',
        'D2.reardiff': 'text_box_any_issue',
        'D3.shocks': 'text_box_broken',
        'D4.exhaust': 'text_box_rattles',
        'D5.propshaft': 'text_box_vibration',
        'D6.leaks': 'text_box_oil_leaks',
        'E1.fpad': 'text_box_front_pad_thickness',
        'E1.fdisc': 'text_box_front_disc',
        'E2.rpad': 'text_box_rear_pad_thickness',
        'E2.rdisc': 'text_box_17',
        'E4.pf': 'text_box_18',
        'E4.pr': 'text_box_22',
        'E4.tread': 'text_box_tyre_tread'
    };

    function mergeSavedInspectionChecklist(checklist, savedData) {
        if (!checklist || !checklist.checks || typeof checklist.checks !== 'object' ||
                !checklist.fields || typeof checklist.fields !== 'object' ||
                !savedData || typeof savedData !== 'object') return false;
        const checks = savedData.checkboxes;
        const textboxes = savedData.textboxes;
        if (!checks || typeof checks !== 'object' ||
                !textboxes || typeof textboxes !== 'object') return false;

        let changed = false;
        Object.entries(SERVER_CHECKLIST_COMPONENTS).forEach(([id, name]) => {
            if (Object.prototype.hasOwnProperty.call(checks, name) &&
                    !Object.prototype.hasOwnProperty.call(checklist.checks, id)) {
                checklist.checks[id] = checks[name] === true;
                changed = true;
            }
        });
        Object.entries(SERVER_CHECKLIST_FIELDS).forEach(([key, name]) => {
            if (Object.prototype.hasOwnProperty.call(textboxes, name) &&
                    !Object.prototype.hasOwnProperty.call(checklist.fields, key)) {
                const value = textboxes[name];
                checklist.fields[key] = value == null ? '' : String(value);
                changed = true;
            }
        });
        return changed;
    }

    function applySavedChecklistToDOM() {
        const card = document.getElementById('checklist-card');
        if (!card) return;
        const checklist = getChecklist();
        Object.entries(checklist.checks).forEach(([id, checked]) => {
            const checkbox = card.querySelector(`[data-cl-item="${id}"]`);
            if (checkbox) checkbox.checked = checked;
        });
        Object.entries(checklist.fields).forEach(([key, value]) => {
            const input = card.querySelector(`[data-cl-field="${key}"]`);
            if (input) input.value = value;
        });
        refreshChecklistUI();
    }

    function checklistStorageKey(reg) {
        return 'bma_inspection_checklist_' + reg;
    }

    function loadChecklist() {
        const data = { reg: state.activeReg, checks: {}, fields: {} };
        try {
            const raw = localStorage.getItem(checklistStorageKey(state.activeReg));
            if (raw) {
                const parsed = JSON.parse(raw);
                if (parsed && typeof parsed === 'object') {
                    data.checks = parsed.checks && typeof parsed.checks === 'object' &&
                        !Array.isArray(parsed.checks) ? parsed.checks : {};
                    data.fields = parsed.fields && typeof parsed.fields === 'object' &&
                        !Array.isArray(parsed.fields) ? parsed.fields : {};
                }
            }
        } catch (e) {
            console.warn('Could not load inspection checklist:', e);
        }
        state.checklist = data;
        state.checklistOpen = false;
    }

    // Lazily (re)loads whenever the active job card changes
    function getChecklist() {
        if (!state.checklist || state.checklist.reg !== state.activeReg) {
            loadChecklist();
        }
        return state.checklist;
    }

    function persistChecklist() {
        const cl = state.checklist;
        if (!cl || !cl.reg) return;
        try {
            localStorage.setItem(checklistStorageKey(cl.reg), JSON.stringify({ checks: cl.checks, fields: cl.fields }));
        } catch (e) {
            console.warn('Could not store inspection checklist:', e);
        }
    }

    function resetChecklist() {
        const reg = state.activeReg;
        state.checklist = { reg: reg, checks: {}, fields: {} };
        state.checklistOpen = false;
        try {
            if (reg) localStorage.removeItem(checklistStorageKey(reg));
        } catch (e) { /* storage unavailable */ }
    }

    function checklistItemId(section, index) {
        return section.id + (index + 1);
    }

    function checklistAttr(value) {
        return sanitizeHTML(String(value == null ? '' : value)).replace(/"/g, '&quot;');
    }

    const INSPECTION_PHOTOS = [
        { code: 'image_1', label: 'Car on jack stands' },
        { code: 'image_2', label: 'Fault or old part' },
        { code: 'image_3', label: 'Dashboard with no warning lights' }
    ];
    // Raw camera files can be large; they are downscaled/compressed before storing,
    // so this limit only guards against absurdly large originals.
    const MAX_INSPECTION_PHOTO_BYTES = 40 * 1024 * 1024;
    const INSPECTION_PHOTO_MAX_DIMENSION = 1600;
    const INSPECTION_PHOTO_JPEG_QUALITY = 0.8;

    function getInspectionPhotoPayload(photos) {
        const payload = {};
        INSPECTION_PHOTOS.forEach(photo => {
            const uploaded = photos.uploads[photo.code];
            const source = uploaded && uploaded.dataUrl
                ? uploaded.dataUrl
                : photos.saved[photo.code];
            payload[photo.code] =
                typeof source === 'string' && source.trim() ? source : null;
        });
        return payload;
    }

    function hasAllInspectionPhotoUploads(photos) {
        return INSPECTION_PHOTOS.every(photo => {
            const uploaded = photos.uploads[photo.code];
            return uploaded && typeof uploaded.dataUrl === 'string' && uploaded.dataUrl.trim();
        });
    }

    function getInspectionPhotoState() {
        if (!state.inspectionPhotos || state.inspectionPhotos.reg !== state.activeReg) {
            state.inspectionPhotos = {
                reg: state.activeReg,
                uploads: {},
                saved: {},
                pending: {},
                loaded: false,
                loading: null
            };
        }
        return state.inspectionPhotos;
    }

    async function loadSavedInspectionPhotoPreviews() {
        const photos = getInspectionPhotoState();
        if (photos.loaded) return;
        if (photos.loading) return photos.loading;

        const reg = state.activeReg;
        photos.loading = anvil.call(mainContent, 'getVehicleInspectionPhotos', reg)
            .then(saved => {
                if (state.activeReg !== reg || state.inspectionPhotos !== photos) return;
                photos.saved = saved && typeof saved === 'object' ? { ...saved } : {};
                const savedChecklist = photos.saved.checklist;
                delete photos.saved.checklist;
                if (mergeSavedInspectionChecklist(getChecklist(), savedChecklist)) {
                    persistChecklist();
                    applySavedChecklistToDOM();
                }
                photos.loaded = true;
                applyInspectionPhotoPreviews();
            })
            .finally(() => {
                photos.loading = null;
            });
        return photos.loading;
    }

    function applyInspectionPhotoPreviews() {
        const photos = state.inspectionPhotos;
        const card = document.getElementById('checklist-card');
        if (!photos || !card || card.dataset.reg !== photos.reg) return;

        INSPECTION_PHOTOS.forEach(photo => {
            const preview = card.querySelector(`[data-inspection-photo-preview="${photo.code}"]`);
            const status = card.querySelector(`[data-inspection-photo-status="${photo.code}"]`);
            if (!preview || !status) return;

            const uploaded = photos.uploads[photo.code];
            const source = uploaded ? uploaded.dataUrl : photos.saved[photo.code];
            preview.hidden = !source;
            if (source) preview.src = source;
            else preview.removeAttribute('src');
            status.textContent = uploaded
                ? `${uploaded.name} — ready to upload`
                : source
                    ? 'Saved photo — will be reused unless replaced.'
                    : 'Required — upload before saving.';
        });
    }

    // Decodes the photo (respecting EXIF orientation), downscales it and re-encodes
    // it as JPEG. Phone camera photos are often 5-15 MB; this brings them to ~200-500 KB.
    async function readInspectionPhoto(file) {
        let source;
        let revoke = null;
        try {
            source = await createImageBitmap(file, { imageOrientation: 'from-image' });
        } catch (e) {
            // Fallback for browsers without createImageBitmap options support
            source = await new Promise((resolve, reject) => {
                const url = URL.createObjectURL(file);
                revoke = () => URL.revokeObjectURL(url);
                const img = new Image();
                img.onload = () => resolve(img);
                img.onerror = () => reject(new Error('Could not decode the photo. Try taking it again.'));
                img.src = url;
            });
        }

        try {
            const w = source.width;
            const h = source.height;
            const scale = Math.min(1, INSPECTION_PHOTO_MAX_DIMENSION / Math.max(w, h));
            const canvas = document.createElement('canvas');
            canvas.width = Math.max(1, Math.round(w * scale));
            canvas.height = Math.max(1, Math.round(h * scale));
            const ctx = canvas.getContext('2d');
            ctx.fillStyle = '#ffffff'; // avoids black background for transparent PNGs
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
            return canvas.toDataURL('image/jpeg', INSPECTION_PHOTO_JPEG_QUALITY);
        } finally {
            if (source && typeof source.close === 'function') source.close();
            if (revoke) revoke();
        }
    }

    async function stageInspectionPhotoUpload(input) {
        const code = input.dataset.inspectionPhoto;
        const file = input.files && input.files[0];
        if (!code || !file) return;

        // Phones may report an empty or HEIC/HEIF type, so also accept by file extension
        const looksLikeImage = (file.type && file.type.startsWith('image/')) ||
            /\.(jpe?g|png|webp|heic|heif)$/i.test(file.name || '');
        if (!looksLikeImage) {
            input.value = '';
            showToast('Choose a photo.', 'error');
            return;
        }
        if (file.size <= 0 || file.size > MAX_INSPECTION_PHOTO_BYTES) {
            input.value = '';
            showToast('This photo is too large. Please try again.', 'error');
            return;
        }

        const photos = getInspectionPhotoState();
        const reg = state.activeReg;
        const pending = readInspectionPhoto(file)
            .then(dataUrl => {
                if (
                    state.activeReg !== reg ||
                    state.inspectionPhotos !== photos ||
                    photos.pending[code] !== pending
                ) return;
                photos.uploads[code] = { dataUrl: dataUrl, name: file.name };
                applyInspectionPhotoPreviews();
            })
            .catch(error => {
                console.error('Could not read an inspection photo:', error);
                showToast((error && error.message) || 'Could not read the selected inspection photo.', 'error');
            })
            .finally(() => {
                if (photos.pending[code] === pending) {
                    delete photos.pending[code];
                }
            });
        photos.pending[code] = pending;
        await pending;
    }

    function inspectionPhotoUploadMarkup() {
        return `
            <section class="cl-photo-section" aria-label="Required vehicle inspection photos" style="margin:1rem 0 1.5rem;">
                <h3>Required inspection photos</h3>
                <p>All three photos are required; saved photos will be reused unless replaced.</p>
                <div class="cl-photo-grid" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap:1rem;">
                    ${INSPECTION_PHOTOS.map(photo => `
                        <div class="cl-photo-card" data-inspection-photo-card="${photo.code}" style="min-width:0; display:flex; flex-direction:column; gap:0.5rem; padding:0.75rem; border:1px solid rgba(59, 130, 246, 0.3); border-radius:0.8rem;">
                            <label for="cl-photo-${photo.code}">${photo.label} <span aria-hidden="true">*</span></label>
                            <input
                                id="cl-photo-${photo.code}"
                                type="file"
                                class="cl-photo-file-input"
                                accept="image/jpeg,image/png,image/webp"
                                capture="environment"
                                data-inspection-photo="${photo.code}"
                                aria-label="Upload ${photo.label}"
                            >
                            <img
                                data-inspection-photo-preview="${photo.code}"
                                alt="${photo.label} preview"
                                hidden
                                style="max-width:100%; max-height:16rem; object-fit:contain;"
                            >
                            <span data-inspection-photo-status="${photo.code}" role="status">Required — upload before saving.</span>
                        </div>
                    `).join('')}
                </div>
            </section>`;
    }

    // Statuses whose Parts Request tab shows the checklist (Review and Work Done entry points)
    const CHECKLIST_STATUSES = ['Checked-In', 'Create Quote', 'Confirm Quote', 'In-Service'];

    function checklistApplies() {
        const service = state.activeServices.find(s => s.jobcardref === state.activeReg);
        return !!service && CHECKLIST_STATUSES.includes(service.status);
    }

    // Pulls whatever is currently on screen into state (covers browser autofill etc.)
    function syncChecklistFromDOM() {
        const card = document.getElementById('checklist-card');
        if (!card) return;
        const cl = getChecklist();
        card.querySelectorAll('[data-cl-item]').forEach(box => { cl.checks[box.dataset.clItem] = box.checked; });
        card.querySelectorAll('[data-cl-field]').forEach(input => { cl.fields[input.dataset.clField] = input.value; });
        persistChecklist();
    }

    function shortChecklistText(text) {
        return text.length > 60 ? text.slice(0, 57).trim() + '...' : text;
    }

    /**
     * Builds the list sent to the server and the list of missing checkboxes / fields.
     * list item: { id, section, section_title, item, checked, fields: [{ name, label, value }] }
     */
    function buildChecklistPayload() {
        const result = { list: [], missing: [] };
        if (!checklistApplies()) return result;

        syncChecklistFromDOM();
        const cl = getChecklist();

        CHECKLIST_SECTIONS.forEach(section => {
            section.items.forEach((parts, i) => {
                const id = checklistItemId(section, i);
                const description = parts.filter(p => typeof p === 'string').join(' ').replace(/\s+/g, ' ').trim();
                const checked = !!cl.checks[id];
                const fields = [];

                if (!checked) {
                    result.missing.push({
                        type: 'checkbox',
                        id: id,
                        message: `${id}: Select the checkbox - "${shortChecklistText(description)}"`
                    });
                }

                parts.forEach(p => {
                    if (typeof p === 'string') return;
                    const key = id + '.' + p.f;
                    const value = String(cl.fields[key] == null ? '' : cl.fields[key]).trim();
                    fields.push({ name: p.f, label: p.l, value: value });
                    if (!value) {
                        result.missing.push({
                            type: 'field',
                            id: id,
                            key: key,
                            message: `${id}: Fill in "${p.l}"`
                        });
                    } else if (p.type === 'decimal' && (!/^\d+(\.\d+)?$/.test(value) || isNaN(parseFloat(value)))) {
                        result.missing.push({
                            type: 'field',
                            id: id,
                            key: key,
                            message: `${id}: Enter a valid decimal number for "${p.l}"`
                        });
                    }
                });

                result.list.push({
                    id: id,
                    section: section.id,
                    section_title: section.title,
                    item: description,
                    checked: checked,
                    fields: fields
                });
            });
        });

        return result;
    }

    function formatChecklistErrors(missing) {
        const boxes = missing.filter(m => m.type === 'checkbox').length;
        const fields = missing.length - boxes;
        const summary = [];
        if (boxes) summary.push(`${boxes} checkbox${boxes > 1 ? 'es' : ''} not selected`);
        if (fields) summary.push(`${fields} field${fields > 1 ? 's' : ''} empty or invalid`);

        const MAX_SHOWN = 8;
        const lines = [`• Vehicle Inspection Checklist is incomplete (${summary.join(', ')}):`];
        missing.slice(0, MAX_SHOWN).forEach(m => lines.push('   – ' + m.message));
        if (missing.length > MAX_SHOWN) {
            lines.push(`   …and ${missing.length - MAX_SHOWN} more (highlighted in red in the checklist)`);
        }
        return lines;
    }

    // Opens the checklist, marks what is missing and jumps to the first one
    function highlightChecklistMissing(missing) {
        const card = document.getElementById('checklist-card');
        if (!card || !missing.length) return;

        card.querySelectorAll('.cl-missing').forEach(el => el.classList.remove('cl-missing'));

        state.checklistOpen = true;
        card.classList.add('open');
        const toggle = document.getElementById('checklist-toggle');
        if (toggle) toggle.setAttribute('aria-expanded', 'true');

        let first = null;
        missing.forEach(m => {
            const el = m.type === 'checkbox'
                ? (card.querySelector('#cl-item-' + m.id) || {}).parentElement
                : card.querySelector(`[data-cl-field="${m.key}"]`);
            if (el) {
                el.classList.add('cl-missing');
                if (!first) first = el;
            }
        });

        if (first) {
            first.scrollIntoView({ behavior: 'smooth', block: 'center' });
            const focusTarget = first.matches('input') ? first : first.querySelector('input');
            if (focusTarget) focusTarget.focus({ preventScroll: true });
        }
    }

    function openInspectionChecklist() {
        const card = document.getElementById('checklist-card');
        if (!card) return;
        state.checklistOpen = true;
        card.classList.add('open');
        const toggle = document.getElementById('checklist-toggle');
        if (toggle) toggle.setAttribute('aria-expanded', 'true');
    }

    function focusMissingInspectionPhoto(codes) {
        if (!codes.length) return;
        openInspectionChecklist();
        const input = document.getElementById('cl-photo-' + codes[0]);
        if (input) {
            input.focus();
            input.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    function renderChecklistCard() {
        if (!checklistApplies()) return '';

        const cl = getChecklist();
        let total = 0;
        let done = 0;

        const sectionsHTML = CHECKLIST_SECTIONS.map(section => {
            const ids = section.items.map((_, i) => checklistItemId(section, i));
            const sectionDone = ids.filter(id => cl.checks[id]).length;
            total += ids.length;
            done += sectionDone;

            const masterClass = sectionDone > 0 && sectionDone < ids.length ? 'cl-check partial' : 'cl-check';

            const itemsHTML = section.items.map((parts, i) => {
                const id = ids[i];
                const plainLabel = parts.filter(p => typeof p === 'string').join(' ');
                const body = parts.map(p => {
                    if (typeof p === 'string') {
                        return `<label class="cl-text" for="cl-item-${id}">${sanitizeHTML(p)}</label>`;
                    }
                    const key = id + '.' + p.f;
                    const isDecimal = p.type === 'decimal';
                    return `<input type="${isDecimal ? 'number' : 'text'}" ${isDecimal ? 'step="0.01" min="0" placeholder="0.0" data-cl-decimal="true"' : ''} class="cl-field cl-field-${p.w}" data-cl-field="${key}" ${(p.w === 'sm' || isDecimal) ? 'inputmode="decimal"' : ''} autocomplete="off" aria-label="${checklistAttr(plainLabel)} (${p.f})" value="${checklistAttr(cl.fields[key])}">`;
                }).join('');
                return `
                    <div class="cl-item">
                        <input type="checkbox" class="cl-check" id="cl-item-${id}" data-cl-item="${id}" ${cl.checks[id] ? 'checked' : ''}>
                        <div class="cl-item-body">${body}</div>
                    </div>`;
            }).join('');

            return `
                <section class="cl-section" data-cl-section-wrap="${section.id}">
                    <div class="cl-section-title">
                        <input type="checkbox" class="${masterClass}" id="cl-section-${section.id}" data-cl-section="${section.id}" ${sectionDone === ids.length ? 'checked' : ''} aria-label="Select all in ${checklistAttr(section.title)}">
                        <label for="cl-section-${section.id}">${sanitizeHTML(section.title)}</label>
                    </div>
                    <div class="cl-items">${itemsHTML}</div>
                </section>`;
        }).join('');

        return `
        <div id="checklist-card" class="checklist-card ${state.checklistOpen ? 'open' : ''}" data-reg="${checklistAttr(state.activeReg)}">
            <button id="checklist-toggle" type="button" class="checklist-toggle" onclick="toggleChecklist()" aria-expanded="${state.checklistOpen ? 'true' : 'false'}" aria-controls="checklist-body">
                <span>🧰 Vehicle Inspection Checklist</span>
                <span class="checklist-toggle-right">
                    <span id="checklist-progress" class="checklist-progress">${done} / ${total}</span>
                    <i data-lucide="chevron-down" class="checklist-chevron" aria-hidden="true"></i>
                </span>
            </button>
            <div id="checklist-body" class="checklist-body">
                <div class="checklist-toolbar">
                    <button type="button" class="checklist-btn" onclick="setChecklistAll(false)">Uncheck All</button>
                    <button type="button" class="checklist-btn checklist-btn-primary" onclick="setChecklistAll(true)">Check All</button>
                </div>
                ${sectionsHTML}
                ${inspectionPhotoUploadMarkup()}
            </div>
        </div>`;
    }

    // Updates section masters + progress badge in place (keeps focus, no re-render)
    function refreshChecklistUI() {
        const cl = state.checklist;
        const card = document.getElementById('checklist-card');
        if (!cl || !card) return;

        let total = 0;
        let done = 0;

        CHECKLIST_SECTIONS.forEach(section => {
            const ids = section.items.map((_, i) => checklistItemId(section, i));
            const sectionDone = ids.filter(id => cl.checks[id]).length;
            total += ids.length;
            done += sectionDone;

            const master = card.querySelector(`[data-cl-section="${section.id}"]`);
            if (master) {
                master.checked = sectionDone === ids.length;
                master.classList.toggle('partial', sectionDone > 0 && sectionDone < ids.length);
            }
        });

        const progress = document.getElementById('checklist-progress');
        if (progress) progress.textContent = `${done} / ${total}`;
    }

    function renderPartsRequestTab() {
        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
        const shouldShowCollapse = state.collapseOpen || !!state.signatureData;
        const activeService = state.activeServices.find(s => s.jobcardref === state.activeReg);
        const shouldShowClearDetails = !state.cameFromWorkDone && activeService?.status !== 'Create Quote' && activeService?.status !== 'Confirm Quote';

        return `
        <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); border-radius:1rem; margin-bottom:2rem; border:2px solid rgba(59, 130, 246, 0.2); overflow:hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);">
            <button 
                id="collapse-toggle" 
                onclick="toggleCollapse()"
                style="width:100%; padding:1.5rem 2rem; background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); border:none; color:white; font-size:1.8rem; font-weight:bold; cursor:pointer; display:flex; justify-content:space-between; align-items:center; transition:all 0.3s ease;">
                <span>📋 Add Tech Notes / List Of Defects</span>
                <i id="collapse-icon" data-lucide="chevron-down" style="width:24px; height:24px; transition:transform 0.3s;" aria-hidden="true"></i>
            </button>
            
            <div id="collapse-content" style="display:${shouldShowCollapse ? 'block' : 'none'}; padding:2rem;">
                <div style="margin-bottom:2rem;">
                    <label for="tech-notes-textarea" style="display:flex; align-items:center; justify-content:space-between; margin-bottom:0.5rem; font-size:1.8rem; font-weight:bold; color:#06b6d4;">
                        <span>Tech Notes</span>
                        <div style="display:flex; gap:0.5rem;">
                            <span id="tech-notes-voice-indicator" class="voice-indicator" aria-hidden="true"></span>
                            <button id="tech-notes-voice-start" type="button" style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem;"><i data-lucide="mic"></i>  </button>
                            <button id="tech-notes-voice-stop" type="button" disabled style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem; opacity:0.6;"><i data-lucide="mic-off"></i>  </button>
                        </div>
                    </label>
                    <textarea 
                        id="tech-notes-textarea" 
                        rows="4" 
                        placeholder="Enter any technical notes or observations..."
                        style="width:100%; padding:1rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical;"
                    >${sanitizeHTML(state.techNotes)}</textarea>
                </div>
                
                <div>
                    <label for="defects-textarea" style="display:flex; align-items:center; justify-content:space-between; margin-bottom:0.5rem; font-size:1.8rem; font-weight:bold; color:#06b6d4;">
                        <span>List of Defects</span>
                        <div style="display:flex; gap:0.5rem;">
                            <span id="defects-voice-indicator" class="voice-indicator" aria-hidden="true"></span>
                            <button id="defects-voice-start" type="button" style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem;"><i data-lucide="mic"></i>  </button>
                            <button id="defects-voice-stop" type="button" disabled style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem; opacity:0.6;"><i data-lucide="mic-off"></i>  </button>
                        </div>
                    </label>
                    <textarea 
                        id="defects-textarea" 
                        rows="4" 
                        placeholder="List any defects found during inspection..."
                        style="width:100%; padding:1rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical;"
                    >${sanitizeHTML(state.defectList)}</textarea>
                </div>

                <div style="margin-top:2rem;">
                    <label for="technician-dropdown" style="display:block; margin-bottom:0.5rem; font-size:1.8rem; font-weight:bold; color:#06b6d4;">Select Technician</label>
                    <select 
                        id="technician-dropdown" 
                        style="width:100%; padding:1rem; font-size:1.8rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; cursor:pointer; appearance:none; -webkit-appearance:none; -moz-appearance:none; background-image:url('data:image/svg+xml;charset=UTF-8,%3csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2724%27 height=%2724%27 viewBox=%270 0 24 24%27 fill=%27none%27 stroke=%27%2306b6d4%27 stroke-width=%272%27 stroke-linecap=%27round%27 stroke-linejoin=%27round%27%3e%3cpolyline points=%276 9 12 15 18 9%27/%3e%3c/svg%3e'); background-repeat:no-repeat; background-position:right 1rem center; background-size:20px; padding-right:3rem;">
                        <option value="" style="background:#1e293b; color:#94a3b8;">-- Select Technician --</option>
                        ${state.technicians.map(tech => `<option value="${sanitizeHTML(tech)}" ${state.selectedTechnician === tech ? 'selected' : ''} style="background:#1e293b; color:white; padding:1rem;">${sanitizeHTML(tech)}</option>`).join('')}
                    </select>
                </div>

                <div style="margin-top:2rem;">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                        <label style="font-size:1.8rem; font-weight:bold; color:#06b6d4;">Technician Signature</label>
                        <button 
                            onclick="clearSignaturePad()" 
                            style="background:linear-gradient(135deg, #dc2626 0%, #b91c1c 100%); color:white; padding:0.5rem 1rem; border-radius:0.5rem; border:2px solid rgba(220, 38, 38, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease;">
                            Clear Signature
                        </button>
                    </div>
                    <canvas 
                        id="signature-canvas"
                        style="display:block; width:100%; height:200px; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); touch-action:none; cursor:crosshair; background:#ffffff;">
                    </canvas>
                    <p style="font-size:1.3rem; color:#94a3b8; margin-top:0.5rem;">Sign above using your mouse or touch screen</p>
                </div>
            </div>
        </div>
        
        ${renderChecklistCard()}
        
        <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); border-radius:1rem; margin-bottom:2rem; border:2px solid rgba(59, 130, 246, 0.2); overflow:hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3); padding:2rem;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1.5rem;">
                <h3 style="font-size:2rem; color:#06b6d4; display:flex; align-items:center; gap:0.5rem;">
                    <span>📦</span> Requested Parts
                </h3>
                <button 
                    onclick="openPartsModal()"
                    class="btn-add-parts">
                    Add Parts
                </button>
            </div>
            ${state.cart.length > 0 ? `
                <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); border-radius:0.8rem; padding:1.5rem;">
                    ${state.cart.map((item, i) => `
                        <div style="padding:1rem; border-bottom:${i < state.cart.length - 1 ? '1px solid rgba(59, 130, 246, 0.2)' : 'none'}; display:flex; justify-content:space-between; align-items:center; font-size:1.6rem; gap:1rem; flex-wrap:wrap;">
                            <div style="flex:1; min-width:150px;">
                                <div style="font-weight:bold; color:#06b6d4; margin-bottom:0.3rem;">${i + 1}. ${sanitizeHTML(item.name)}</div>
                                ${item.category ? `<div style="color:#94a3b8; font-size:1.4rem;">${sanitizeHTML(item.category)}</div>` : ''}
                            </div>
                            ${state.editingCartIndex === i ? `
                            <div style="display:flex; align-items:center; gap:1rem;">
                                <div style="display:flex; flex-direction:column; align-items:center;">
                                    <span style="color:#94a3b8; font-size:1.1rem;">QTY</span>
                                    <input 
                                        type="number" 
                                        id="requested-part-qty-${i}"
                                        value="${item.quantity}" 
                                        min="0.01"
                                        step="0.01"
                                        aria-label="New quantity for ${sanitizeHTML(item.name)}"
                                        onkeydown="if(event.key==='Enter'){saveCartItemEdit(${i});} else if(event.key==='Escape'){cancelCartItemEdit();}"
                                        style="width:90px; padding:0.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; text-align:center;"
                                    >
                                </div>
                                <button 
                                    onclick="saveCartItemEdit(${i})" 
                                    aria-label="Save quantity for ${sanitizeHTML(item.name)}"
                                    style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; border:none; border-radius:0.5rem; padding:0.5rem 1rem; cursor:pointer; font-size:1.4rem; font-weight:bold; transition:all 0.3s ease; display:flex; align-items:center; gap:0.3rem;"
                                    onmouseover="this.style.transform='scale(1.05)'"
                                    onmouseout="this.style.transform='scale(1)'">
                                    <i data-lucide="check" style="width:16px; height:16px;"></i>
                                    Save
                                </button>
                                <button 
                                    onclick="cancelCartItemEdit()" 
                                    aria-label="Cancel editing ${sanitizeHTML(item.name)}"
                                    style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; border:none; border-radius:0.5rem; padding:0.5rem 1rem; cursor:pointer; font-size:1.4rem; font-weight:bold; transition:all 0.3s ease; display:flex; align-items:center; gap:0.3rem;"
                                    onmouseover="this.style.transform='scale(1.05)'"
                                    onmouseout="this.style.transform='scale(1)'">
                                    <i data-lucide="x" style="width:16px; height:16px;"></i>
                                    Cancel
                                </button>
                            </div>
                            ` : `
                            <div style="display:flex; align-items:center; gap:1.5rem;">
                                <div style="color:#facc15; font-weight:bold; font-size:1.8rem;">
                                    Qty: ${item.quantity}
                                </div>
                                <button 
                                    onclick="editCartItem(${i})" 
                                    aria-label="Edit ${sanitizeHTML(item.name)}"
                                    style="background:linear-gradient(135deg, #3b82f6 0%, #2563eb 100%); color:white; border:none; border-radius:0.5rem; padding:0.5rem 1rem; cursor:pointer; font-size:1.4rem; font-weight:bold; transition:all 0.3s ease; display:flex; align-items:center; gap:0.3rem;"
                                    onmouseover="this.style.transform='scale(1.05)'"
                                    onmouseout="this.style.transform='scale(1)'">
                                    <i data-lucide="pencil" style="width:16px; height:16px;"></i>
                                    Edit
                                </button>
                                <button 
                                    onclick="removeFromCart(${i})" 
                                    aria-label="Remove ${sanitizeHTML(item.name)} from cart"
                                    style="background:linear-gradient(135deg, #ef4444 0%, #dc2626 100%); color:white; border:none; border-radius:0.5rem; padding:0.5rem 1rem; cursor:pointer; font-size:1.4rem; font-weight:bold; transition:all 0.3s ease; display:flex; align-items:center; gap:0.3rem;"
                                    onmouseover="this.style.transform='scale(1.05)'"
                                    onmouseout="this.style.transform='scale(1)'">
                                    <i data-lucide="trash-2" style="width:16px; height:16px;"></i>
                                    Remove
                                </button>
                            </div>
                            `}
                        </div>
                    `).join('')}
                    <div style="margin-top:1rem; padding-top:1rem; border-top:2px solid rgba(59, 130, 246, 0.3); display:flex; justify-content:space-between; align-items:center;">
                        <span style="font-size:1.8rem; font-weight:bold; color:#06b6d4;">Total Items:</span>
                        <span style="font-size:2rem; font-weight:bold; color:#facc15;">${state.cart.length}</span>
                    </div>
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span style="font-size:1.8rem; font-weight:bold; color:#06b6d4;">Total Quantity:</span>
                        <span style="font-size:2rem; font-weight:bold; color:#facc15;">${totalQuantity.toFixed(2)}</span>
                    </div>
                </div>
            ` : `
                <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); border-radius:0.8rem; padding:2rem; text-align:center;">
                    <p style="color:#94a3b8; font-size:1.6rem;">No parts added yet. Click "Add Parts" to add parts to your request.</p>
                </div>
            `}
        </div>
        
        <div style="display:flex; gap:1rem; justify-content:flex-end; margin-bottom:2rem;">
            ${shouldShowClearDetails ? `
            <button 
                onclick="clearPartsDetails()" 
                style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:1.2rem 2.5rem; border-radius:0.8rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease;">
                Clear Details
            </button>
            ` : ''}
            <button 
                id="save-details-button"
                type="button"
                onclick="savePartsDetails()" 
                aria-busy="false"
                style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:1.2rem 2.5rem; border-radius:0.8rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease; box-shadow: 0 4px 15px rgba(34, 197, 94, 0.3); display:inline-flex; align-items:center; justify-content:center; gap:0.7rem;">
                <span class="save-details-spinner" aria-hidden="true"></span>
                <span data-save-details-label>Save Details</span>
            </button>
        </div>
        `;
    }

    // Add these new functions after your existing functions

    function openPartsModal() {
        // Create modal overlay
        const modalOverlay = document.createElement('div');
        modalOverlay.className = 'modal-overlay';
        modalOverlay.id = 'parts-modal-overlay';

        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);

        modalOverlay.innerHTML = `
        <div class="modal-container">
            <div class="modal-header">
                <h2 class="modal-title">Add Parts to Request</h2>
                <button class="modal-close-btn" onclick="closePartsModal()" aria-label="Close modal">
                    ✕
                </button>
            </div>
            <div class="modal-body">
                <div style="position:relative; max-width:600px; margin:0 auto 2rem;">
                    <input 
                        type="text" 
                        id="modal-parts-search" 
                        class="search-input" 
                        placeholder="Search parts by name..." 
                        value="${sanitizeHTML(state.partsSearchQuery)}" 
                        style="font-size:1.8rem; padding:1.2rem 1.2rem 1.2rem 4rem; width:100%;">
                    <span style="position:absolute; left:1.2rem; top:1.4rem; color:#94a3b8; font-size:1.8rem;">🔍</span>
                </div>
                
                <div id="modal-parts-results">
                    ${state.partsSearchQuery ? renderModalPartsSearchResults() : renderModalCategoryGrid()}
                </div>
            </div>
            <div class="modal-cart-summary">
                <div class="modal-cart-info">
                    Items in Cart: <span class="modal-cart-count">${state.cart.length}</span>
                    <span style="margin-left:2rem;">Total Quantity: <span class="modal-cart-count">${totalQuantity.toFixed(2)}</span></span>
                </div>
                <button 
                    onclick="closePartsModal()"
                    style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:1rem 2rem; border-radius:0.8rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem; transition:all 0.3s ease;">
                    Done
                </button>
            </div>
        </div>
    `;

        document.body.appendChild(modalOverlay);

        // Trigger animation
        setTimeout(() => {
            modalOverlay.classList.add('active');
        }, 10);

        // Attach search listener
        const modalSearchInput = document.getElementById('modal-parts-search');
        if (modalSearchInput) {
            const debouncedSearch = debounce((value) => {
                state.partsSearchQuery = value.trim();
                updateModalPartsResults();
            }, 300);

            modalSearchInput.oninput = (e) => {
                debouncedSearch(e.target.value);
            };

            modalSearchInput.onkeydown = (e) => {
                if (e.key === 'Enter') {
                    state.partsSearchQuery = e.target.value.trim();
                    updateModalPartsResults();
                }
            };

            modalSearchInput.focus();
        }

        // Close on overlay click
        modalOverlay.onclick = (e) => {
            if (e.target === modalOverlay) {
                closePartsModal();
            }
        };

        // Prevent body scroll
        document.body.style.overflow = 'hidden';

        lucide.createIcons();
    }

    function closePartsModal() {
        const modalOverlay = document.getElementById('parts-modal-overlay');
        if (modalOverlay) {
            modalOverlay.classList.remove('active');
            setTimeout(() => {
                modalOverlay.remove();
                document.body.style.overflow = '';
            }, 300);
        }

        // Update the main view to show updated cart
        renderRequestParts();
    }

    function openCheckoutModal() {
        // Create modal overlay
        const modalOverlay = document.createElement('div');
        modalOverlay.className = 'modal-overlay';
        modalOverlay.id = 'checkout-modal-overlay';

        const totalItems = state.cart.reduce((sum, item) => sum + item.quantity, 0);

        modalOverlay.innerHTML = `
        <div class="modal-container">
            <div class="modal-header">
                <h2 class="modal-title">🛒 Checkout</h2>
                <button class="modal-close-btn" onclick="closeCheckoutModal()" aria-label="Close modal">
                    ✕
                </button>
            </div>
            <div class="modal-body" style="padding:2rem;">
                ${state.cart.length === 0 ? `
                    <div style="text-align:center; padding:4rem 2rem;">
                        <div style="font-size:6rem; margin-bottom:1rem;">🛒</div>
                        <h3 style="font-size:2.5rem; color:#94a3b8; margin-bottom:1rem;">Your cart is empty</h3>
                        <p style="color:#64748b; font-size:1.6rem;">Add parts from the Request Parts page to continue</p>
                    </div>
                ` : `
                    <div style="margin-bottom:2rem;">
                        <h3 style="font-size:2rem; color:#06b6d4; margin-bottom:1.5rem;">Cart Items</h3>
                        ${state.cart.map((item, i) => `
                            <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); border-radius:0.8rem; padding:1.5rem; margin-bottom:1rem; display:flex; justify-content:space-between; align-items:center; border:2px solid rgba(59, 130, 246, 0.2);">
                                <div>
                                    <p style="font-size:1.8rem; font-weight:bold; color:white; margin-bottom:0.5rem;">${sanitizeHTML(item.name)}</p>
                                    <p style="color:#94a3b8; font-size:1.4rem;">${sanitizeHTML(item.category || 'N/A')} ${item.partNo ? `• ${sanitizeHTML(item.partNo)}` : ''}</p>
                                </div>
                                <div style="display:flex; align-items:center; gap:1rem;">
                                    <div style="display:flex; flex-direction:column; align-items:center;">
                                        <span style="color:#94a3b8; font-size:1.2rem;">QTY</span>
                                        <span
                                            id="modal-cart-qty-${i}"
                                            aria-label="Quantity for ${sanitizeHTML(item.name)}"
                                            style="width:80px; padding:0.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; text-align:center; display:inline-block;">
                                            ${item.quantity}
                                        </span>
                                    </div>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                    <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); border-radius:1rem; padding:2rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.3);">
                        <h3 style="font-size:2.5rem; margin-bottom:1rem; color:#06b6d4;">Total: ${totalItems.toFixed(2)} Units</h3>
                        <p style="color:#94a3b8; font-size:1.6rem;">Return to Request Parts to confirm your order</p>
                    </div>
                `}
            </div>
        </div>
    `;

        document.body.appendChild(modalOverlay);

        // Trigger animation
        setTimeout(() => {
            modalOverlay.classList.add('active');
        }, 10);

        // Close on overlay click
        modalOverlay.onclick = (e) => {
            if (e.target === modalOverlay) {
                closeCheckoutModal();
            }
        };

        // Prevent body scroll
        document.body.style.overflow = 'hidden';

        lucide.createIcons();
    }

    function closeCheckoutModal() {
        const modalOverlay = document.getElementById('checkout-modal-overlay');
        if (modalOverlay) {
            modalOverlay.classList.remove('active');
            setTimeout(() => {
                modalOverlay.remove();
                document.body.style.overflow = '';
            }, 300);
        }
    }

    function updateModalPartsResults() {
        const resultsContainer = document.getElementById('modal-parts-results');
        if (resultsContainer) {
            resultsContainer.innerHTML = state.partsSearchQuery ? 
                renderModalPartsSearchResults() : 
                renderModalCategoryGrid();
            lucide.createIcons();
        }
    }

    function updateModalCartSummary() {
        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
        const cartCounts = document.querySelectorAll('.modal-cart-count');
        if (cartCounts.length >= 2) {
            cartCounts[0].textContent = state.cart.length;
            cartCounts[1].textContent = totalQuantity.toFixed(2);
        }
    }

    function renderModalCategoryGrid() {
        return `
        <div class="category-grid">
            ${state.categories.map(c => {
                const categoryParts = state.parts.filter(p => categorize(p) === c.id);
                const uniqueNames = new Set(categoryParts.map(p => p.name));
                return `
                    <button onclick="selectModalCategory('${c.id}')" class="category-card ${c.color}" aria-label="View ${sanitizeHTML(c.name)} category">
                        <span class="category-icon">${c.icon}</span>
                        <span class="category-name">${sanitizeHTML(c.name)}</span>
                        <span style="font-size:1.8rem; color:#000000;">
                            ${uniqueNames.size} Items
                        </span>
                    </button>
                `;
            }).join('')}
        </div>
    `;
    }

    function renderModalPartsSearchResults() {
        if (!state.partsSearchQuery) return '';

        const searchTerm = state.partsSearchQuery.toLowerCase();
        const matchedParts = state.parts.filter(p => 
            p.name.toLowerCase().includes(searchTerm) ||
            (p.category && p.category.toLowerCase().includes(searchTerm)) ||
            (p.partNo && p.partNo.toLowerCase().includes(searchTerm))
                                               );

        const uniquePartsMap = new Map();
        matchedParts.forEach(part => {
            const normalizedName = part.name.trim().toLowerCase();
        if (!uniquePartsMap.has(normalizedName)) {
            uniquePartsMap.set(normalizedName, part);
        }
    });

    const uniqueMatchedParts = Array.from(uniquePartsMap.values());

    if (uniqueMatchedParts.length === 0) {
        return `
            <div style="text-align:center; padding:3rem;">
                <p style="font-size:2rem; color:#94a3b8;">No parts found matching "${sanitizeHTML(state.partsSearchQuery)}"</p>
                <button onclick="clearModalPartsSearch()" style="margin-top:1rem; background:linear-gradient(135deg, #dc2626 0%, #b91c1c 100%); color:white; padding:1rem 2rem; border-radius:0.8rem; border:2px solid rgba(220, 38, 38, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem;">Clear Search</button>
            </div>
        `;
    }

    return `
        <div style="margin-bottom:2rem; display:flex; justify-content:space-between; align-items:center;">
            <h3 style="font-size:2rem; color:#06b6d4;">Found ${uniqueMatchedParts.length} part(s) matching "${sanitizeHTML(state.partsSearchQuery)}"</h3>
            <button onclick="clearModalPartsSearch()" style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.8rem 1.5rem; border-radius:0.8rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem;">Clear Search</button>
        </div>
        <div class="category-grid">${renderModalParts(uniqueMatchedParts)}</div>
        `;
    }

    function renderModalCategoryParts(categoryId) {
        const filtered = state.parts.filter(p => categorize(p) === categoryId);
    
        const uniquePartsMap = new Map();
        filtered.forEach(part => {
            if (!uniquePartsMap.has(part.name)) {
                uniquePartsMap.set(part.name, part);
            }
        });
    
        const uniqueParts = Array.from(uniquePartsMap.values());
        const category = state.categories.find(c => c.id === categoryId);
    
        return `
            <div style="margin-bottom:2rem;">
                <button 
                    onclick="backToModalCategories()" 
                    style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.8rem 1.5rem; border-radius:0.8rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem; display:flex; align-items:center; gap:0.5rem;">
                    <i data-lucide="arrow-left" style="width:18px; height:18px;"></i>
                    Back to Categories
                </button>
            </div>
            <h3 style="font-size:2.5rem; margin-bottom:2rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                ${category ? category.icon : '📦'} ${category ? sanitizeHTML(category.name) : 'Parts'}
            </h3>
            <div class="category-grid">${renderModalParts(uniqueParts)}</div>
        `;
    }
    
    function renderModalParts(arr) {
        return arr.map((p, index) => `
            <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); backdrop-filter:blur(10px); padding:2rem; border-radius:1.5rem; display:flex; flex-direction:column; justify-content:space-between; gap:1.5rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.2); transition:all 0.3s ease; box-shadow: 0 10px 20px rgba(0, 0, 0, 0.3);" onmouseover="this.style.transform='translateY(-5px)'; this.style.borderColor='rgba(59, 130, 246, 0.5)'; this.style.boxShadow='0 15px 30px rgba(59, 130, 246, 0.3)';" onmouseout="this.style.transform=''; this.style.borderColor='rgba(59, 130, 246, 0.2)'; this.style.boxShadow='0 10px 20px rgba(0, 0, 0, 0.3)';">
                <div>
                    <h3 style="font-size:2rem; color:#06b6d4;">${sanitizeHTML(p.name)}</h3>
                    <p style="color:#94a3b8; margin-top:0.5rem">Category: ${sanitizeHTML(p.category || 'N/A')}</p>
                </div>
                <div style="display:flex; flex-direction:column; gap:1rem; align-items:center;">
                    <div style="width:100%;">
                        <label for="modal-qty-${index}" style="display:block; color:#94a3b8; font-size:1.4rem; margin-bottom:0.5rem;">Quantity</label>
                        <input 
                            type="number" 
                            id="modal-qty-${index}" 
                            min="0" 
                            step="0.01" 
                            value="1" 
                            placeholder="0.00"
                            aria-label="Quantity for ${sanitizeHTML(p.name)}"
                            style="width:100%; padding:0.8rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; text-align:center;"
                        >
                    </div>
                    <button onclick="addToCartFromModal('${p.name.replace(/'/g, "\\'")}', 'modal-qty-${index}')" class="add-btn-circular" aria-label="Add ${sanitizeHTML(p.name)} to cart">+</button>
                </div>
            </div>
        `).join('');
    }


    function renderCustomerFeedbackTab() {
        return `
        <div style="max-width:900px; margin:0 auto;">
            <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); padding:3rem; border-radius:2rem; border:2px solid rgba(59, 130, 246, 0.3); box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);">
                <h3 style="font-size:2.5rem; margin-bottom:2rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Customer Feedback</h3>
                
                <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); padding:2rem; border-radius:1rem; margin-bottom:2rem; border:2px solid rgba(59, 130, 246, 0.2);">
                    <p style="font-size:1.8rem; color:#000000; margin-bottom:1rem;">
                        <strong style="color:#facc15;">JobCard Reference:</strong> ${sanitizeHTML(state.activeReg)}
                    </p>
                </div>
                
                <div style="margin-bottom:2rem;">
                    <label for="customer-response-textarea" style="display:block; margin-bottom:1rem; font-size:2rem; font-weight:bold; color:#06b6d4;">
                        📝 Response
                    </label>
                    <textarea 
                        id="customer-response-textarea" 
                        rows="6" 
                        placeholder="Customer's response or feedback regarding the service will appear here..."
                        style="width:100%; padding:1.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical; line-height:1.6;"
                    >${sanitizeHTML(state.customerResponse)}</textarea>
                    <p style="font-size:1.3rem; color:#94a3b8; margin-top:0.5rem;">Document any customer concerns, requests, or approvals here.</p>
                </div>
                
                <div style="margin-bottom:2rem;">
                    <label for="approved-parts-textarea" style="display:block; margin-bottom:1rem; font-size:2rem; font-weight:bold; color:#06b6d4;">
                         Approved Parts
                    </label>
                    <textarea 
                        id="approved-parts-textarea" 
                        rows="6" 
                        placeholder="Parts approved by the customer for installation/replacement will appear here..."
                        style="width:100%; padding:1.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical; line-height:1.6;"
                    >${sanitizeHTML(state.approvedParts)}</textarea>
                    <p style="font-size:1.3rem; color:#94a3b8; margin-top:0.5rem;">Enter each approved part on a new line or separate with commas.</p>
                </div>
            </div>
        </div>
        `;
    }

    function renderWorkDoneTab() {
        const service = state.activeServices.find(s => s.jobcardref === state.activeReg);
        
        if (!service) {
            return `
            <div style="text-align:center; padding:3rem;">
                <p style="font-size:2rem; color:#94a3b8;">Service information not found for ${sanitizeHTML(state.activeReg)}</p>
            </div>
            `;
        }

        return `
        <div style="max-width:900px; margin:0 auto;">
            <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); padding:3rem; border-radius:2rem; border:2px solid rgba(59, 130, 246, 0.3); box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);">
                <h3 style="font-size:2.5rem; margin-bottom:2rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Work Done Report</h3>
                <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); padding:2rem; border-radius:1rem; margin-bottom:2rem; border:2px solid rgba(59, 130, 246, 0.2);">
                    <p style="font-size:1.8rem; color:#000000; margin-bottom:0.8rem;">
                        <strong style="color:#facc15;">JobCard Reference:</strong> ${sanitizeHTML(service.jobcardref)}
                    </p>
                    <p style="font-size:1.8rem; color:#000000; margin-bottom:0.8rem;">
                        <strong style="color:#06b6d4;">Technician:</strong> ${sanitizeHTML(service.tech)}
                    </p>
                    <p style="font-size:1.8rem; color:#000000;">
                        <strong style="color:#06b6d4;">Instruction:</strong> ${sanitizeHTML(service.instruction)}
                    </p>
                </div>
                <div style="margin-bottom:2rem;">
                <label for="workdone-textarea" style="display:flex; align-items:center; justify-content:space-between; margin-bottom:1rem; font-size:2rem; font-weight:bold; color:#06b6d4;">
                    <span>📋 Work Completed Description</span>
                    <div style="display:flex; gap:0.5rem;">
                        <span id="workdone-voice-indicator" class="voice-indicator" aria-hidden="true"></span>
                        <button id="workdone-voice-start" type="button" style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem;"><i data-lucide="mic"></i></i> </button>
                        <button id="workdone-voice-stop" type="button" disabled style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.4rem 0.8rem; border-radius:0.5rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:2.2rem; opacity:0.6;"><i data-lucide="mic-off"></i> </button>
                    </div>
                </label>
                <textarea 
                    id="workdone-textarea" 
                    rows="8" 
                    placeholder="Enter detailed description of all work performed on this vehicle..."
                    style="width:100%; padding:1.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; resize:vertical; line-height:1.6;"
                >${sanitizeHTML(service.workDone || '')}</textarea>
                <p style="font-size:1.3rem; color:#94a3b8; margin-top:0.5rem;">Include all repairs, replacements, adjustments, and services performed.</p>
            </div>

            <div style="display:flex; gap:1rem; justify-content:flex-end; margin-top:3rem;">
                <button 
                    onclick="saveWorkDoneFromTab()" 
                    style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color:white; padding:1.2rem 2.5rem; border-radius:0.8rem; border:2px solid rgba(34, 197, 94, 0.3); font-weight:bold; cursor:pointer; font-size:1.8rem; transition:all 0.3s ease; box-shadow: 0 4px 15px rgba(34, 197, 94, 0.3);">
                    <i data-lucide="save" style="width:20px; height:20px; display:inline-block; vertical-align:middle; margin-right:0.5rem;" aria-hidden="true"></i>
                    Save Work Done
                </button>
            </div>
        </div>
    </div>
    `;
    }


    // ===========================
    // DATA POPULATION FUNCTIONS (FIXED - NO INFINITE LOOP)
    // ===========================

    /**
     * Populates form fields with existing job card data from the server
     * Called when the parts request form is initialized
     */
    async function populateExistingJobCardData() {
        try {
            // Validate we have a job card reference
            if (!state.activeReg) {
                return;
            }

            //  SKIP if data was already loaded for this jobcard reference
            if (state.dataLoadedForReg === state.activeReg) {
                return;
            }

            // Prevent multiple simultaneous population calls (PREVENTS INFINITE LOOP)
            if (state.isPopulatingData) {
                return;
            }

            state.isPopulatingData = true;

            // Fetch data from server
            const jobCardData = await anvil.call(
                mainContent,
                'get_jobcard_and_defect_details',
                state.activeReg
            );

            // Handle empty results
            if (!jobCardData || jobCardData.length === 0) {
                state.isPopulatingData = false;
                return;
            }

            // Get the most recent record (server orders by ID DESC)
            const latestRecord = jobCardData[0];

            // ============================================
            // POPULATE TECH NOTES
            // ============================================
            if (latestRecord.Notes) {
                state.techNotes = latestRecord.Notes;
                const techNotesTextarea = document.getElementById('tech-notes-textarea');
                if (techNotesTextarea) {
                    techNotesTextarea.value = latestRecord.Notes;
                }
            }

            // ============================================
            // POPULATE DEFECTS
            // ============================================
            if (latestRecord.Defects) {
                state.defectList = latestRecord.Defects;
                const defectsTextarea = document.getElementById('defects-textarea');
                if (defectsTextarea) {
                    defectsTextarea.value = latestRecord.Defects;
                }
            }

            // ============================================
            // POPULATE TECHNICIAN DROPDOWN
            // ============================================
            if (latestRecord.PreparedByStaff) {
                state.selectedTechnician = latestRecord.PreparedByStaff;
                const technicianDropdown = document.getElementById('technician-dropdown');
                if (technicianDropdown) {
                    const optionExists = Array.from(technicianDropdown.options).some(
                        opt => opt.value === latestRecord.PreparedByStaff
                    );
                    
                    if (optionExists) {
                        technicianDropdown.value = latestRecord.PreparedByStaff;
                    } else {
                        console.warn('Technician not found in dropdown:', latestRecord.PreparedByStaff);
                    }
                }
            }

            // ============================================
            // POPULATE SIGNATURE CANVAS
            // ============================================
            if (latestRecord.Signature) {
                const signatureDataURL = `data:image/png;base64,${latestRecord.Signature}`;
                state.signatureData = signatureDataURL;
                
                await loadSignatureFromBase64(signatureDataURL);
                
                if (!state.collapseOpen) {
                    state.collapseOpen = true;
                    const collapseContent = document.getElementById('collapse-content');
                    if (collapseContent) {
                        collapseContent.style.display = 'block';
                    }
                }
            }

            // ============================================
            // POPULATE REQUESTED PARTS
            // ============================================
            if (latestRecord.RequestedParts) {
                try {
                    let requestedParts;
                    
                    // Check if it's JSON format or plain text format
                    if (typeof latestRecord.RequestedParts === 'string') {
                        const trimmed = latestRecord.RequestedParts.trim();
                        
                        // Try JSON parse first
                        if (trimmed.startsWith('[') || trimmed.startsWith('{')) {
                            try {
                                requestedParts = JSON.parse(trimmed);
                            } catch (jsonError) {
                                // Not valid JSON, treat as text format
                                requestedParts = parseRequestedPartsText(trimmed);
                            }
                        } else {
                            // Plain text format - parse it
                            requestedParts = parseRequestedPartsText(trimmed);
                        }
                    } else if (Array.isArray(latestRecord.RequestedParts)) {
                        requestedParts = latestRecord.RequestedParts;
                    }
                    
                    state.cart = [];

                    if (Array.isArray(requestedParts) && requestedParts.length > 0) {
                        state.cart = requestedParts.map(part => ({
                            name: part.name || part.Name || '',
                            category: part.category || part.Category || '',
                            partNo: part.partNo || part.PartNo || part.part_no || '',
                            quantity: parseFloat(part.quantity || part.Quantity || 0)
                        }));
                        
                        // Update ONLY cart badge (no re-render)
                        updateCartBadgeOnly();
                    } else {
                        console.log('No parts found in RequestedParts');
                    }
                } catch (parseError) {
                    console.error('Error parsing RequestedParts:', parseError);
                    console.log('RequestedParts value:', latestRecord.RequestedParts);
                }
            }

            // ============================================
            // POPULATE INSPECTION CHECKLIST
            // ============================================
            if (Array.isArray(latestRecord.Checklist) && latestRecord.Checklist.length > 0) {
                const cl = getChecklist();
                latestRecord.Checklist.forEach(entry => {
                    if (!entry || !entry.id) return;
                    cl.checks[entry.id] = !!entry.checked;
                    if (Array.isArray(entry.fields)) {
                        entry.fields.forEach(f => {
                            if (f && f.name != null) {
                                cl.fields[entry.id + '.' + f.name] = f.value != null ? String(f.value) : '';
                            }
                        });
                    }
                });
                persistChecklist();
            }

            state.isPopulatingData = false;
            
            //  Mark data as loaded for this jobcard
            state.dataLoadedForReg = state.activeReg;

            // Clear any pending display updates
            if (state.pendingDisplayUpdate) {
                clearTimeout(state.pendingDisplayUpdate);
            }

            // Schedule display update
            state.pendingDisplayUpdate = setTimeout(() => {
                state.pendingDisplayUpdate = null;
                updatePartsListDisplay();
            }, 100);

        } catch (error) {
            console.error('❌ Error loading job card data:', error);
            state.isPopulatingData = false;
        }
    }

    /**
     * Parses plain text RequestedParts format into array of part objects
     * Expected format: "1. Part Name (Category) - Qty: X"
     */
    function parseRequestedPartsText(text) {
        if (!text || typeof text !== 'string') {
            return [];
        }

        const parts = [];
        const lines = text.split('\n');

        for (const line of lines) {
            const trimmedLine = line.trim();
            if (!trimmedLine) continue;

            // Parse format: "1. Abs Module E70 (Brake System) - Qty: 1"
            // or: "Abs Module E70 (Brake System) - Qty: 1"
            
            // Remove leading number and dot if present
            let workingLine = trimmedLine.replace(/^\d+\.\s*/, '');
            
            // Extract quantity (e.g., "- Qty: 1")
            const qtyMatch = workingLine.match(/[–-]\s*Qty:\s*(\d+(?:\.\d+)?)/i);
            const quantity = qtyMatch ? parseFloat(qtyMatch[1]) : 1;
            
            // Remove quantity part from the line
            if (qtyMatch) {
                workingLine = workingLine.substring(0, qtyMatch.index).trim();
            }
            
            // Extract category (text in parentheses)
            const categoryMatch = workingLine.match(/\(([^)]+)\)/);
            const category = categoryMatch ? categoryMatch[1].trim() : '';
            
            // Remove category part to get the part name
            let name = workingLine;
            if (categoryMatch) {
                name = workingLine.replace(/\s*\([^)]+\)\s*$/, '').trim();
            }
            
            if (name) {
                parts.push({
                    name: name,
                    category: category,
                    partNo: '', // Not available in text format
                    quantity: quantity
                });
            }
        }

        return parts;
    }

    /**
     * Loads a base64 signature image onto the signature canvas
     */
    function loadSignatureFromBase64(dataURL) {
        return new Promise((resolve, reject) => {
            const canvas = document.getElementById('signature-canvas');
            if (!canvas) {
                console.error('Signature canvas not found');
                reject(new Error('Canvas not found'));
                return;
            }

            const ctx = canvas.getContext('2d');
            const img = new Image();

            img.onload = function() {
                try {
                    ctx.fillStyle = '#ffffff';
                    ctx.fillRect(0, 0, canvas.width, canvas.height);
                    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

                    if (typeof signaturePadInstance !== 'undefined' && signaturePadInstance) {
                        signaturePadInstance.isSigned = true;
                    }
                    resolve();
                } catch (error) {
                    console.error('Error drawing signature:', error);
                    reject(error);
                }
            };

            img.onerror = function(error) {
                console.error('Failed to load signature image');
                reject(error);
            };

            img.src = dataURL;
        });
    }

    /**
     * Updates ONLY the cart badge (prevents infinite loop)
     */
    function updateCartBadgeOnly() {
        const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
        
        if (typeof cartCount !== 'undefined' && cartCount) {
            cartCount.innerText = Math.round(totalQuantity);
            
            if (totalQuantity > 0) {
                cartCount.classList.remove('hidden');
            } else {
                cartCount.classList.add('hidden');
            }
        }
    }

    /**
     * Updates just the parts list HTML in the DOM (not entire page)
     */
    function updatePartsListDisplay() {
        // Clear any pending display updates to prevent race conditions
        if (state.pendingDisplayUpdate) {
            clearTimeout(state.pendingDisplayUpdate);
            state.pendingDisplayUpdate = null;
        }

        // Find the parts tab content
        const partsTabContent = document.getElementById('parts-tab-content');
        if (!partsTabContent || state.activePartsTab !== 'request') {
            return;
        }

        // Re-render just the tab content
        partsTabContent.innerHTML = renderPartsTabContent();
        applyInspectionPhotoPreviews();
        
        // Re-attach event listeners WITHOUT calling populate again
        attachPartsListenersOnly();

        // Re-init signature if needed
        if (state.collapseOpen || state.signatureData) {
            initSignaturePad();
        }

        // Re-init icons
        if (typeof lucide !== 'undefined') {
            lucide.createIcons();
        }
    }

    /**
     * Attaches event listeners WITHOUT population (prevents loop)
     */
    function attachPartsListenersOnly() {
        const techNotesTextarea = document.getElementById('tech-notes-textarea');
        const defectsTextarea = document.getElementById('defects-textarea');
        const technicianDropdown = document.getElementById('technician-dropdown');
        const techNotesVoiceStart = document.getElementById('tech-notes-voice-start');
        const techNotesVoiceStop = document.getElementById('tech-notes-voice-stop');
        const techNotesVoiceIndicator = document.getElementById('tech-notes-voice-indicator');
        const defectsVoiceStart = document.getElementById('defects-voice-start');
        const defectsVoiceStop = document.getElementById('defects-voice-stop');
        const defectsVoiceIndicator = document.getElementById('defects-voice-indicator');

        // NOTE: Do NOT call populateExistingJobCardData() here!

        if (techNotesTextarea) {
            techNotesTextarea.oninput = (e) => {
                state.techNotes = e.target.value;
            };
        }

        if (defectsTextarea) {
            defectsTextarea.oninput = (e) => {
                state.defectList = e.target.value;
            };
        }

        if (technicianDropdown) {
            technicianDropdown.onchange = (e) => {
                state.selectedTechnician = e.target.value;
            };
        }

        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const supportsSpeech = !!SpeechRecognition;

        function bindSpeechToTextarea(textarea, startBtn, stopBtn, indicator, onText) {
            if (!textarea || !startBtn || !stopBtn) return;
            if (!supportsSpeech) {
                startBtn.disabled = true;
                stopBtn.disabled = true;
                startBtn.textContent = 'Voice Unsupported';
                return;
            }

            let recognition = null;
            let isListening = false;
            let indicatorTimeout = null;
            let lastFinalTranscript = '';
            let pendingLine = '';
            let pendingTimer = null;
            const PAUSE_MS = 800;

            const setButtons = (listening) => {
                isListening = listening;
                startBtn.disabled = listening;
                stopBtn.disabled = !listening;
                stopBtn.style.opacity = listening ? '1' : '0.6';
                stopBtn.style.color = listening ? '#ef4444' : 'white';
            };

            const showIndicator = () => {
                if (!indicator) return;
                indicator.classList.add('voice-indicator--active');
                if (indicatorTimeout) clearTimeout(indicatorTimeout);
                indicatorTimeout = setTimeout(() => {
                    indicator.classList.remove('voice-indicator--active');
                }, 1200);
            };

            const flushPendingLine = () => {
                if (!pendingLine.trim()) return;
                const needsNewLine = textarea.value && !textarea.value.endsWith('\n');
                textarea.value += (needsNewLine ? '\n' : '') + pendingLine.trim();
                textarea.scrollTop = textarea.scrollHeight;
                if (onText) onText(textarea.value);
                pendingLine = '';
            };

            const startListening = () => {
                if (isListening) return;
                recognition = new SpeechRecognition();
                recognition.continuous = true;
                recognition.interimResults = true;
                recognition.lang = 'en-US';

                recognition.onstart = () => {
                    lastFinalTranscript = '';
                    pendingLine = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                };

                recognition.onresult = (event) => {
                    let transcript = '';
                    let hasSpeech = false;
                    for (let i = event.resultIndex; i < event.results.length; ++i) {
                        const chunk = event.results[i][0].transcript || '';
                        if (chunk.trim()) hasSpeech = true;
                        if (event.results[i].isFinal) {
                            const finalChunk = event.results[i][0].transcript || '';
                            if (finalChunk) {
                                if (finalChunk.startsWith(lastFinalTranscript)) {
                                    transcript += finalChunk.slice(lastFinalTranscript.length);
                                } else {
                                    transcript += finalChunk;
                                }
                                lastFinalTranscript = finalChunk;
                            }
                        }
                    }
                    if (hasSpeech) {
                        showIndicator();
                    }
                    if (transcript) {
                        const cleaned = transcript.trim();
                        if (cleaned) {
                            pendingLine = pendingLine ? `${pendingLine} ${cleaned}` : cleaned;
                            if (pendingTimer) clearTimeout(pendingTimer);
                            pendingTimer = setTimeout(() => {
                                flushPendingLine();
                                pendingTimer = null;
                            }, PAUSE_MS);
                        }
                    }
                };

                recognition.onend = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.onerror = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.start();
                setButtons(true);
            };

            const stopListening = () => {
                if (!recognition) return;
                recognition.stop();
                setButtons(false);
            };

            startBtn.onclick = startListening;
            stopBtn.onclick = stopListening;
        }

        bindSpeechToTextarea(
            techNotesTextarea,
            techNotesVoiceStart,
            techNotesVoiceStop,
            techNotesVoiceIndicator,
            (value) => { state.techNotes = value; }
        );

        bindSpeechToTextarea(
            defectsTextarea,
            defectsVoiceStart,
            defectsVoiceStop,
            defectsVoiceIndicator,
            (value) => { state.defectList = value; }
        );

        if (state.collapseOpen || state.signatureData) {
            initSignaturePad();
        }

        const partsInput = document.getElementById('parts-search');
        if (partsInput) {
            const debouncedSearch = debounce((value) => {
                state.partsSearchQuery = value.trim();
                renderRequestParts();
            }, 300);

            partsInput.oninput = (e) => {
                debouncedSearch(e.target.value);
            };

            partsInput.onkeydown = (e) => {
                if (e.key === 'Enter') {
                    state.partsSearchQuery = e.target.value.trim();
                    renderRequestParts();
                }
            };

            partsInput.onclick = (e) => e.target.focus();
        }
    }

    function attachPartsRequestListeners() {
        const techNotesTextarea = document.getElementById('tech-notes-textarea');
        const defectsTextarea = document.getElementById('defects-textarea');
        const technicianDropdown = document.getElementById('technician-dropdown');
        const techNotesVoiceStart = document.getElementById('tech-notes-voice-start');
        const techNotesVoiceStop = document.getElementById('tech-notes-voice-stop');
        const techNotesVoiceIndicator = document.getElementById('tech-notes-voice-indicator');
        const defectsVoiceStart = document.getElementById('defects-voice-start');
        const defectsVoiceStop = document.getElementById('defects-voice-stop');
        const defectsVoiceIndicator = document.getElementById('defects-voice-indicator');

        //  POPULATE EXISTING DATA (only on first call, prevented by flag)
        populateExistingJobCardData();

        if (techNotesTextarea) {
            techNotesTextarea.oninput = (e) => {
                state.techNotes = e.target.value;
            };
        }

        if (defectsTextarea) {
            defectsTextarea.oninput = (e) => {
                state.defectList = e.target.value;
            };
        }

        if (technicianDropdown) {
            technicianDropdown.onchange = (e) => {
                state.selectedTechnician = e.target.value;
            };
        }

        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const supportsSpeech = !!SpeechRecognition;

        function bindSpeechToTextarea(textarea, startBtn, stopBtn, indicator, onText) {
            if (!textarea || !startBtn || !stopBtn) return;
            if (!supportsSpeech) {
                startBtn.disabled = true;
                stopBtn.disabled = true;
                startBtn.textContent = 'Voice Unsupported';
                return;
            }

            let recognition = null;
            let isListening = false;
            let indicatorTimeout = null;
            let lastFinalTranscript = '';
            let pendingLine = '';
            let pendingTimer = null;
            const PAUSE_MS = 800;

            const setButtons = (listening) => {
                isListening = listening;
                startBtn.disabled = listening;
                stopBtn.disabled = !listening;
                stopBtn.style.opacity = listening ? '1' : '0.6';
                stopBtn.style.color = listening ? '#ef4444' : 'white';
            };

            const showIndicator = () => {
                if (!indicator) return;
                indicator.classList.add('voice-indicator--active');
                if (indicatorTimeout) clearTimeout(indicatorTimeout);
                indicatorTimeout = setTimeout(() => {
                    indicator.classList.remove('voice-indicator--active');
                }, 1200);
            };

            const flushPendingLine = () => {
                if (!pendingLine.trim()) return;
                const needsNewLine = textarea.value && !textarea.value.endsWith('\n');
                textarea.value += (needsNewLine ? '\n' : '') + pendingLine.trim();
                textarea.scrollTop = textarea.scrollHeight;
                if (onText) onText(textarea.value);
                pendingLine = '';
            };

            const startListening = () => {
                if (isListening) return;
                recognition = new SpeechRecognition();
                recognition.continuous = true;
                recognition.interimResults = true;
                recognition.lang = 'en-US';

                recognition.onstart = () => {
                    lastFinalTranscript = '';
                    pendingLine = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                };

                recognition.onresult = (event) => {
                    let transcript = '';
                    let hasSpeech = false;
                    for (let i = event.resultIndex; i < event.results.length; ++i) {
                        const chunk = event.results[i][0].transcript || '';
                        if (chunk.trim()) hasSpeech = true;
                        if (event.results[i].isFinal) {
                            const finalChunk = event.results[i][0].transcript || '';
                            if (finalChunk) {
                                if (finalChunk.startsWith(lastFinalTranscript)) {
                                    transcript += finalChunk.slice(lastFinalTranscript.length);
                                } else {
                                    transcript += finalChunk;
                                }
                                lastFinalTranscript = finalChunk;
                            }
                        }
                    }
                    if (hasSpeech) {
                        showIndicator();
                    }
                    if (transcript) {
                        const cleaned = transcript.trim();
                        if (cleaned) {
                            pendingLine = pendingLine ? `${pendingLine} ${cleaned}` : cleaned;
                            if (pendingTimer) clearTimeout(pendingTimer);
                            pendingTimer = setTimeout(() => {
                                flushPendingLine();
                                pendingTimer = null;
                            }, PAUSE_MS);
                        }
                    }
                };

                recognition.onend = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.onerror = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.start();
                setButtons(true);
            };

            const stopListening = () => {
                if (!recognition) return;
                recognition.stop();
                setButtons(false);
            };

            startBtn.onclick = startListening;
            stopBtn.onclick = stopListening;
        }

        bindSpeechToTextarea(
            techNotesTextarea,
            techNotesVoiceStart,
            techNotesVoiceStop,
            techNotesVoiceIndicator,
            (value) => { state.techNotes = value; }
        );

        bindSpeechToTextarea(
            defectsTextarea,
            defectsVoiceStart,
            defectsVoiceStop,
            defectsVoiceIndicator,
            (value) => { state.defectList = value; }
        );

        if (state.collapseOpen || state.signatureData) {
            initSignaturePad();
        }

        const partsInput = document.getElementById('parts-search');
        if (partsInput) {
            const debouncedSearch = debounce((value) => {
                state.partsSearchQuery = value.trim();
                renderRequestParts();
            }, 300);

            partsInput.oninput = (e) => {
                debouncedSearch(e.target.value);
            };

            partsInput.onkeydown = (e) => {
                if (e.key === 'Enter') {
                    state.partsSearchQuery = e.target.value.trim();
                    renderRequestParts();
                }
            };

            partsInput.onclick = (e) => e.target.focus();
        }
    }

    function attachFeedbackListeners() {
        const responseTextarea = document.getElementById('customer-response-textarea');
        const approvedPartsTextarea = document.getElementById('approved-parts-textarea');

        if (responseTextarea) {
            responseTextarea.oninput = (e) => {
                state.customerResponse = e.target.value;
            };
        }

        if (approvedPartsTextarea) {
            approvedPartsTextarea.oninput = (e) => {
                state.approvedParts = e.target.value;
            };
        }

        lucide.createIcons();
    }

    function attachWorkDoneListeners() {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const supportsSpeech = !!SpeechRecognition;

        function bindSpeechToTextarea(textarea, startBtn, stopBtn, indicator, onText) {
            if (!textarea || !startBtn || !stopBtn) return;
            if (!supportsSpeech) {
                startBtn.disabled = true;
                stopBtn.disabled = true;
                startBtn.textContent = 'Voice Unsupported';
                return;
            }

            let recognition = null;
            let isListening = false;
            let indicatorTimeout = null;
            let lastFinalTranscript = '';
            let pendingLine = '';
            let pendingTimer = null;
            const PAUSE_MS = 800;

            const setButtons = (listening) => {
                isListening = listening;
                startBtn.disabled = listening;
                stopBtn.disabled = !listening;
                stopBtn.style.opacity = listening ? '1' : '0.6';
                stopBtn.style.color = listening ? '#ef4444' : 'white';
            };

            const showIndicator = () => {
                if (!indicator) return;
                indicator.classList.add('voice-indicator--active');
                if (indicatorTimeout) clearTimeout(indicatorTimeout);
                indicatorTimeout = setTimeout(() => {
                    indicator.classList.remove('voice-indicator--active');
                }, 1200);
            };

            const flushPendingLine = () => {
                if (!pendingLine.trim()) return;
                const needsNewLine = textarea.value && !textarea.value.endsWith('\n');
                textarea.value += (needsNewLine ? '\n' : '') + pendingLine.trim();
                textarea.scrollTop = textarea.scrollHeight;
                if (onText) onText(textarea.value);
                pendingLine = '';
            };

            const startListening = () => {
                if (isListening) return;
                recognition = new SpeechRecognition();
                recognition.continuous = true;
                recognition.interimResults = true;
                recognition.lang = 'en-US';

                recognition.onstart = () => {
                    lastFinalTranscript = '';
                    pendingLine = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                };

                recognition.onresult = (event) => {
                    let transcript = '';
                    let hasSpeech = false;
                    for (let i = event.resultIndex; i < event.results.length; ++i) {
                        const chunk = event.results[i][0].transcript || '';
                        if (chunk.trim()) hasSpeech = true;
                        if (event.results[i].isFinal) {
                            const finalChunk = event.results[i][0].transcript || '';
                            if (finalChunk) {
                                if (finalChunk.startsWith(lastFinalTranscript)) {
                                    transcript += finalChunk.slice(lastFinalTranscript.length);
                                } else {
                                    transcript += finalChunk;
                                }
                                lastFinalTranscript = finalChunk;
                            }
                        }
                    }
                    if (hasSpeech) {
                        showIndicator();
                    }
                    if (transcript) {
                        const cleaned = transcript.trim();
                        if (cleaned) {
                            pendingLine = pendingLine ? `${pendingLine} ${cleaned}` : cleaned;
                            if (pendingTimer) clearTimeout(pendingTimer);
                            pendingTimer = setTimeout(() => {
                                flushPendingLine();
                                pendingTimer = null;
                            }, PAUSE_MS);
                        }
                    }
                };

                recognition.onend = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.onerror = () => {
                    setButtons(false);
                    if (indicatorTimeout) clearTimeout(indicatorTimeout);
                    if (indicator) indicator.classList.remove('voice-indicator--active');
                    lastFinalTranscript = '';
                    if (pendingTimer) {
                        clearTimeout(pendingTimer);
                        pendingTimer = null;
                    }
                    flushPendingLine();
                };

                recognition.start();
                setButtons(true);
            };

            const stopListening = () => {
                if (!recognition) return;
                recognition.stop();
                setButtons(false);
            };

            startBtn.onclick = startListening;
            stopBtn.onclick = stopListening;
        }

        const workDoneTextarea = document.getElementById('work-done-textarea');
        const workDoneStart = document.getElementById('work-done-voice-start');
        const workDoneStop = document.getElementById('work-done-voice-stop');
        const workDoneIndicator = document.getElementById('work-done-voice-indicator');

        const workdoneTextarea = document.getElementById('workdone-textarea');
        const workdoneStart = document.getElementById('workdone-voice-start');
        const workdoneStop = document.getElementById('workdone-voice-stop');
        const workdoneIndicator = document.getElementById('workdone-voice-indicator');

        bindSpeechToTextarea(
            workDoneTextarea,
            workDoneStart,
            workDoneStop,
            workDoneIndicator,
            (value) => {
                const service = state.activeServices.find(s => s.jobcardref === state.currentWorkDoneReg);
                if (service) service.workDone = value;
            }
        );

        bindSpeechToTextarea(
            workdoneTextarea,
            workdoneStart,
            workdoneStop,
            workdoneIndicator,
            (value) => {
                const service = state.activeServices.find(s => s.jobcardref === state.activeReg);
                if (service) service.workDone = value;
            }
        );

        lucide.createIcons();
    }

    function renderCategory() {
        const filtered = state.parts.filter(p => categorize(p) === state.selectedCategory.id);

        const uniquePartsMap = new Map();
        filtered.forEach(part => {
            if (!uniquePartsMap.has(part.name)) {
                uniquePartsMap.set(part.name, part);
            }
        });

        const uniqueParts = Array.from(uniquePartsMap.values());

        mainContent.innerHTML = `
    <h2 style="font-size:2.5rem; margin-bottom:2rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">${state.selectedCategory.icon} ${sanitizeHTML(state.selectedCategory.name)}</h2>
    <div class="category-grid">${renderParts(uniqueParts)}</div>
`;
    }

    function renderCategoryGrid() {
        return `
    <div class="category-grid">
        ${state.categories.map(c => {
            const categoryParts = state.parts.filter(p => categorize(p) === c.id);
            const uniqueNames = new Set(categoryParts.map(p => p.name));
            return `
                <button onclick="selectCategory('${c.id}')" class="category-card ${c.color}" aria-label="View ${sanitizeHTML(c.name)} category">
                    <span class="category-icon">${c.icon}</span>
                    <span class="category-name">${sanitizeHTML(c.name)}</span>
                    <span style="font-size:1.8rem; color:#000000;">
                        ${uniqueNames.size} Items
                    </span>
                </button>
            `;
        }).join('')}
    </div>
`;
    }

    function renderPartsSearchResults() {
        if (!state.partsSearchQuery) return '';

        const searchTerm = state.partsSearchQuery.toLowerCase();
        const matchedParts = state.parts.filter(p => 
            p.name.toLowerCase().includes(searchTerm) ||
            (p.category && p.category.toLowerCase().includes(searchTerm)) ||
            (p.partNo && p.partNo.toLowerCase().includes(searchTerm))
                                               );

        const uniquePartsMap = new Map();
        matchedParts.forEach(part => {
            const normalizedName = part.name.trim().toLowerCase();
            if (!uniquePartsMap.has(normalizedName)) {
                uniquePartsMap.set(normalizedName, part);
            }
        });

        const uniqueMatchedParts = Array.from(uniquePartsMap.values());

        if (uniqueMatchedParts.length === 0) {
            return `
        <div style="text-align:center; padding:3rem;">
            <p style="font-size:2rem; color:#94a3b8;">No parts found matching "${sanitizeHTML(state.partsSearchQuery)}"</p>
            <button onclick="clearPartsSearch()" style="margin-top:1rem; background:linear-gradient(135deg, #dc2626 0%, #b91c1c 100%); color:white; padding:1rem 2rem; border-radius:0.8rem; border:2px solid rgba(220, 38, 38, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem;">Clear Search</button>
        </div>
    `;
        }

        return `
    <div style="margin-bottom:2rem; display:flex; justify-content:space-between; align-items:center;">
        <h3 style="font-size:2rem; color:#06b6d4;">Found ${uniqueMatchedParts.length} part(s) matching "${sanitizeHTML(state.partsSearchQuery)}"</h3>
        <button onclick="clearPartsSearch()" style="background:linear-gradient(135deg, #64748b 0%, #475569 100%); color:white; padding:0.8rem 1.5rem; border-radius:0.8rem; border:2px solid rgba(100, 116, 139, 0.3); font-weight:bold; cursor:pointer; font-size:1.6rem;">Clear Search</button>
    </div>
    <div class="category-grid">${renderParts(uniqueMatchedParts)}</div>
`;
    }

    function renderSearch() {
        const resultCats = [...new Set(state.searchResults.map(p => categorize(p)))].filter(c => c !== 'other');
        const filtered = state.activeSearchFilter === 'all' ? 
            state.searchResults : 
            state.searchResults.filter(p => categorize(p) === state.activeSearchFilter);
            
        mainContent.innerHTML = `
            <h2 style="font-size:2.5rem; margin-bottom:1.5rem;">Results (${filtered.length})</h2>
            <div style="display:flex; gap:0.75rem; flex-wrap:wrap; margin-bottom:2rem;">
                <button onclick="setSearchFilter('all')" style="padding:0.75rem 1.5rem; border-radius:2rem; border:none; cursor:pointer; font-weight:bold; font-size:1.5rem; ${state.activeSearchFilter === 'all' ? 'background:#dc2626; color:white;' : 'background:#334155; color:#94a3b8;'}">All</button>
                ${resultCats.map(cid => {
                    const cat = state.categories.find(c => c.id === cid);
                    return `<button onclick="setSearchFilter('${cid}')" style="padding:0.75rem 1.5rem; border-radius:2rem; border:none; cursor:pointer; font-weight:bold; font-size:1.5rem; ${state.activeSearchFilter === cid ? 'background:#dc2626; color:white;' : 'background:#334155; color:#94a3b8;'}">${sanitizeHTML(cat ? cat.name : cid)}</button>`;
                }).join('')}
            </div>
            <div class="category-grid">${renderParts(filtered)}</div>
        `;
    }

    function renderParts(arr) {
        return arr.map((p, index) => `
        <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); backdrop-filter:blur(10px); padding:2rem; border-radius:1.5rem; display:flex; flex-direction:column; justify-content:space-between; gap:1.5rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.2); transition:all 0.3s ease; box-shadow: 0 10px 20px rgba(0, 0, 0, 0.3);" onmouseover="this.style.transform='translateY(-5px)'; this.style.borderColor='rgba(59, 130, 246, 0.5)'; this.style.boxShadow='0 15px 30px rgba(59, 130, 246, 0.3)';" onmouseout="this.style.transform=''; this.style.borderColor='rgba(59, 130, 246, 0.2)'; this.style.boxShadow='0 10px 20px rgba(0, 0, 0, 0.3)';">
            <div>
                <h3 style="font-size:2rem; color:#06b6d4;">${sanitizeHTML(p.name)}</h3>
                <p style="color:#94a3b8; margin-top:0.5rem">Category: ${sanitizeHTML(p.category || 'N/A')}</p>
            </div>
            <div style="display:flex; flex-direction:column; gap:1rem; align-items:center;">
                <div style="width:100%;">
                    <label for="qty-${index}" style="display:block; color:#94a3b8; font-size:1.4rem; margin-bottom:0.5rem;">Quantity</label>
                    <input 
                        type="number" 
                        id="qty-${index}" 
                        min="0" 
                        step="0.01" 
                        value="1" 
                        placeholder="0.00"
                        aria-label="Quantity for ${sanitizeHTML(p.name)}"
                        style="width:100%; padding:0.8rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; text-align:center;"
                    >
                </div>
                <button onclick="addToCart('${p.name.replace(/'/g, "\\'")}', '${index}')" class="add-btn-circular" aria-label="Add ${sanitizeHTML(p.name)} to cart">+</button>
            </div>
        </div>`).join('');
    }

    function renderCheckout() {
        const totalItems = state.cart.reduce((sum, item) => sum + item.quantity, 0);

        mainContent.innerHTML = `
        <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); padding:3rem; border-radius:2rem; border:4px solid rgba(59, 130, 246, 0.5); max-width:800px; margin:2rem auto; box-shadow: 0 20px 60px rgba(59, 130, 246, 0.3);">
            <h2 style="text-align:center; margin-bottom:2rem; font-size:2.5rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Your Order</h2>
            <div style="margin-bottom:2rem;">
                ${state.cart.length === 0 ? '<p style="text-align:center; font-size:1.8rem;">Your cart is empty.</p>' : state.cart.map((item, i) => `
                    <div style="padding:1rem; border-bottom:1px solid rgba(59, 130, 246, 0.2); display:flex; justify-content:space-between; align-items:center; font-size:1.8rem; gap:1rem;">
                        <div style="min-width:40px; font-size:2rem; font-weight:bold; color:#06b6d4;">${i + 1}.</div>
                        <div style="flex:1;">
                            <strong>${sanitizeHTML(item.name)}</strong><br>
                            <small style="color:#94a3b8;">${sanitizeHTML(item.category)}</small>
                        </div>
                        <div style="display:flex; align-items:center; gap:1rem;">
                            <div style="display:flex; flex-direction:column; align-items:center;">
                                <span style="color:#94a3b8; font-size:1.2rem;">QTY</span>
                                <input 
                                    type="number" 
                                    id="cart-qty-${i}"
                                    value="${item.quantity}" 
                                    min="0.01"
                                    step="0.01"
                                    onchange="updateCartQuantity(${i}, this.value)"
                                    aria-label="Quantity for ${sanitizeHTML(item.name)}"
                                    style="width:80px; padding:0.5rem; font-size:1.6rem; border-radius:0.8rem; border:2px solid rgba(59, 130, 246, 0.3); background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); color:white; text-align:center;"
                                >
                            </div>
                            <button onclick="removeFromCart(${i})" aria-label="Remove ${sanitizeHTML(item.name)} from cart" style="color:#ef4444; background:none; border:none; cursor:pointer; font-size:1.5rem;">
                                <i data-lucide="trash-2" aria-hidden="true"></i>
                            </button>
                        </div>
                    </div>
                `).join('')}
            </div>
            ${state.cart.length > 0 ? `
                <div style="text-align:center; padding:2rem 0;">
                    <h3 style="font-size:2rem; margin-bottom:1rem; color:#06b6d4;">Total: ${totalItems.toFixed(2)} Units</h3>
                    <p style="color:#94a3b8; font-size:1.6rem;">Return to Request Parts to confirm your order</p>
                </div>
            ` : ''}
        </div>`;
    }

    function renderSuccess() {
        const id = window.lastOrderID;
        const originalTitle = document.title;
        document.title = `Order_Ticket_${id}`;

        mainContent.innerHTML = `
            <div style="text-align:center; padding:4rem 2rem; background:linear-gradient(135deg, rgba(30, 41, 59, 0.95) 0%, rgba(15, 23, 42, 0.95) 100%); backdrop-filter:blur(20px); border-radius:2rem; max-width:600px; margin:2rem auto; border:4px solid rgba(34, 197, 94, 0.5); box-shadow: 0 20px 60px rgba(34, 197, 94, 0.3);">
                <div style="background:linear-gradient(135deg, #22c55e 0%, #16a34a 100%); width:80px; height:80px; border-radius:50%; margin:0 auto 1.5rem; display:flex; align-items:center; justify-content:center; font-size:3rem; box-shadow: 0 10px 30px rgba(34, 197, 94, 0.5);">✓</div>
                <h2 style="font-size:2.5rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Order Confirmed</h2>
                <div style="font-size:4rem; color:#facc15; margin:1.5rem 0; border:2px dashed rgba(59, 130, 246, 0.3); padding:1rem; border-radius:1rem; display:inline-block;">#${id}</div>
                <div style="margin:2rem 0;"><img src="https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=ORDER-${id}" alt="QR Code for order ${id}"></div>
                <div style="display:flex; flex-direction:column; gap:1rem;">
                    <button id="print-ticket-btn" class="btn-print">🖨️ Print Ticket</button>
                    <button onclick="goToHome()" style="background:linear-gradient(135deg, #dc2626 0%, #b91c1c 100%); color:white; padding:1.2rem; border-radius:0.8rem; border:2px solid rgba(220, 38, 38, 0.3); font-weight:bold; cursor:pointer; font-size:2.4rem; transition:all 0.3s ease;">Finish</button>
                </div>
            </div>`;

        document.getElementById('print-ticket-btn').onclick = () => window.print();

        setTimeout(() => { 
            if (state.currentView === 'success') { 
                document.title = originalTitle; 
                goToHome(); 
            } 
        }, 20000);
    }

    function renderAdmin() {
        const totalItems = state.orderHistory.reduce((sum, order) => sum + order.itemCount, 0);
        
        mainContent.innerHTML = `
            <div>
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2rem;">
                    <h2 style="font-size:3rem; background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Admin Dashboard</h2>
                    <button onclick="goToHome()" style="background:linear-gradient(135deg, #dc2626 0%, #b91c1c 100%); color:white; border:2px solid rgba(220, 38, 38, 0.3); padding:1rem 2rem; border-radius:1rem; cursor:pointer; font-weight:bold; font-size:2.4rem; transition:all 0.3s ease;">Exit Admin</button>
                </div>
                <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:1.5rem; margin-bottom:2rem;">
                    <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); backdrop-filter:blur(10px); padding:2rem; border-radius:1rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.2);"><h4 style="color:#06b6d4; font-size:1.5rem;">Orders Today</h4><p style="font-size:2.5rem; font-weight:bold;">${state.orderHistory.length}</p></div>
                    <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); backdrop-filter:blur(10px); padding:2rem; border-radius:1rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.2);"><h4 style="color:#06b6d4; font-size:1.5rem;">Total Items</h4><p style="font-size:2.5rem; font-weight:bold;">${totalItems}</p></div>
                    <div style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%); backdrop-filter:blur(10px); padding:2rem; border-radius:1rem; text-align:center; border:2px solid rgba(59, 130, 246, 0.2);"><h4 style="color:#06b6d4; font-size:1.5rem;">Session Clock</h4><p style="font-size:2.5rem; font-weight:bold;">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</p></div>
                </div>
                <div style="background:linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%); backdrop-filter:blur(10px); border-radius:1rem; overflow:hidden; border:2px solid rgba(59, 130, 246, 0.2);">
                    <table style="width:100%; border-collapse:collapse; text-align:center;">
                        <thead style="background:linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%);">
                            <tr style="font-size:2.4rem;"><th style="padding:1rem; font-size:2.4rem; text-align:center; color:#06b6d4;">Time</th><th style="padding:1rem; font-size:2.4rem; text-align:center; color:#06b6d4;">Order ID</th><th style="padding:1rem; font-size:2.4rem; text-align:center; color:#06b6d4;">Items</th></tr>
                        </thead>
                        <tbody>
                            ${state.orderHistory.map(o => `
                                <tr style="border-bottom:1px solid rgba(59, 130, 246, 0.2); font-size:2.4rem;">
                                    <td data-label="Time" style="padding:1rem; text-align:center;">${o.time}</td>
                                    <td data-label="ID" style="padding:1rem; text-align:center;">#${o.id}</td>
                                    <td data-label="Counter" style="padding:1rem; text-align:center;">${o.itemCount} Units</td>
                                </tr>`).reverse().join('')}
                        </tbody>
                    </table>
                </div>
                <button onclick="clearStats()" style="margin-top:2rem; background:none; border:2px solid #ef4444; color:#ef4444; padding:0.8rem 1.5rem; border-radius:0.8rem; cursor:pointer; font-weight:bold; font-size:2.4rem; transition:all 0.3s ease;">Clear Session Data</button>
            </div>`;
    }

    function updateBreadcrumbs() {
        if (state.currentView === 'home' || state.currentView === 'success' || state.currentView === 'workDone') { 
            breadcrumbContainer.classList.add('hidden'); 
            return; 
        }
        breadcrumbContainer.classList.remove('hidden');

        let breadcrumb = `<span onclick="goToHome()" style="cursor:pointer; color:#06b6d4; font-weight:bold;">Home</span>`;

        if (state.currentView === 'Request Parts') {
            breadcrumb += ` > Request Parts`;
        } else if (state.currentView === 'category' || state.currentView === 'checkout') {
            breadcrumb += ` > <span style="color:#06b6d4; font-weight:bold;">Request Parts</span>`;
        }

        if (state.currentView === 'category') {
            breadcrumb += ` > Category`;
        } else if (state.currentView === 'checkout') {
            breadcrumb += ` > Checkout`;
        } else if (state.currentView !== 'Request Parts' && state.currentView !== 'home') {
            breadcrumb += ` > ${state.currentView.charAt(0).toUpperCase() + state.currentView.slice(1)}`;
        }

        breadcrumbContainer.innerHTML = breadcrumb;
    }

    // ===========================
    // EVENT HANDLERS
    // ===========================

    function goToHome() {
        resetServiceHistoryState();
        state.currentView = 'home';
        state.serviceSearchQuery = '';
        state.currentStatusFilter = 'all';
        state.currentWorkDoneReg = null;
        state.activeReg = null;
        state.partsSearchQuery = '';
        state.techNotes = '';
        state.defectList = '';
        state.activePartsTab = 'request';
        state.customerResponse = '';
        state.approvedParts = '';
        state.cart = [];
        state.selectedTechnician = '';
        state.signatureData = '';
        state.dataLoadedForReg = null; //  Reset data loaded flag
        state.cameFromWorkDone = false; //  Reset work done flag
        
        clearNavigationHistory();
        
        cartCount.innerText = 0;
        cartCount.classList.add('hidden');
        
        render();
    }

    function setupListeners() {
        // Global window functions for onclick handlers
        window.selectCategory = (id) => { 
            pushNavigation('category', { 
                selectedCategory: state.categories.find(c => c.id === id) 
            });
        };

        window.switchPartsTab = async (tabName) => {
            state.activePartsTab = tabName;
            
            //  When switching to feedback tab, fetch parts and feedback data
            if (tabName === 'feedback' && state.activeReg) {
                await loadPartsAndFeedback();
            }
            
            renderRequestParts();
        };
        
        //  NEW FUNCTION: Fetch parts and feedback data from server
        async function loadPartsAndFeedback() {
            try {
                            
                // Call the Anvil server function
                const data = await anvil.call(
                    mainContent, 
                    'getCustomerFeedback', 
                    state.activeReg
                );
                            
                if (data && data.length > 0) {
                    // Build approved parts list (formatted string with parts and quantities)
                    const approvedPartsList = data
                        .map((row, index) => `${index + 1}. ${row.Item} - Qty: ${row.QuantityIssued}`)
                        .join('\n');
                    
                    // Get customer remarks (assuming all rows have the same Remarks)
                    const customerRemarks = data[0].Remarks || '';
                    
                    // Update state
                    state.approvedParts = approvedPartsList;
                    state.customerResponse = customerRemarks;
                    
                    
                } else {
                    // Clear the textareas if no data found
                    state.approvedParts = '';
                    state.customerResponse = '';
                }
                
            } catch (err) {
                console.error('Error fetching parts and feedback:', err);
                await customAlert(
                    'Failed to load parts and feedback data. Please try again.',
                    '❌ Error'
                );
            }
        }

        window.clearPartsDetails = async () => {
            const confirmed = await customConfirm(
                'Are you sure you want to clear Tech Notes, List of Defects, Requested Parts, Technician, Signature, and Inspection Checklist?',
                'Clear All Details'
            );

            if (confirmed) {
                state.techNotes = '';
                state.defectList = '';
                state.cart = [];
                state.partsSearchQuery = '';
                state.selectedTechnician = '';
                state.signatureData = '';
                state.collapseOpen = false;
                state.dataLoadedForReg = null; //  Reset to allow re-loading data if needed
                resetChecklist();
                
                const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
                cartCount.innerText = Math.round(totalQuantity);
                cartCount.classList.toggle('hidden', state.cart.length === 0);
                
                renderRequestParts();
                await customAlert('All details have been cleared.', 'Cleared');
            }
        };

        const savePartsDetailsHandler = async () => {
            // Get current values from DOM elements
            const techNotesTextarea = document.getElementById('tech-notes-textarea');
            const defectsTextarea = document.getElementById('defects-textarea');
            const technicianDropdown = document.getElementById('technician-dropdown');

            if (techNotesTextarea) {
                state.techNotes = techNotesTextarea.value;
            }
            if (defectsTextarea) {
                state.defectList = defectsTextarea.value;
            }
            if (technicianDropdown) {
                state.selectedTechnician = technicianDropdown.value;
            }

            //  IMPROVED VALIDATION - Collect all errors
            const errors = [];

            if (!state.techNotes.trim() && !state.defectList.trim()) {
                errors.push('• Tech notes and defects are required');
            }

            if (!state.selectedTechnician) {
                errors.push('• Please select a technician');
            }

            const signature = getSignatureData();
            if (!signature || signature.length === 0) {
                errors.push('• Signature is required');
            }

            //  Vehicle Inspection Checklist: every checkbox ticked and every field filled
            const requiresChecklist = checklistApplies();
            const inspectionPhotos = getInspectionPhotoState();
            await Promise.all(Object.values(inspectionPhotos.pending));
            let checklistResult = buildChecklistPayload();
            if (
                requiresChecklist &&
                (!hasAllInspectionPhotoUploads(inspectionPhotos) ||
                    checklistResult.missing.length > 0)
            ) {
                try {
                    await loadSavedInspectionPhotoPreviews();
                } catch (error) {
                    console.error('Could not load saved inspection photos before saving:', error);
                    showToast('Could not load saved inspection photos. Please try again.', 'error');
                    return;
                }
                checklistResult = buildChecklistPayload();
            }
            const inspectionImagePayload = requiresChecklist
                ? getInspectionPhotoPayload(inspectionPhotos)
                : {};
            const missingPhotoCodes = requiresChecklist
                ? INSPECTION_PHOTOS
                    .filter(photo => !inspectionImagePayload[photo.code])
                    .map(photo => photo.code)
                : [];
            if (missingPhotoCodes.length > 0) {
                const missingPhotoNames = INSPECTION_PHOTOS
                    .filter(photo => missingPhotoCodes.includes(photo.code))
                    .map(photo => photo.label);
                errors.push(
                    '• Add the missing vehicle inspection photos: ' +
                    missingPhotoNames.join(', ')
                );
            }
            if (checklistResult.missing.length > 0) {
                errors.push(...formatChecklistErrors(checklistResult.missing));
            }

            //  Show alert if ANY validation fails
            if (errors.length > 0) {
                await customAlert(
                    'Please complete the following:\n\n' + errors.join('\n'),
                    ' Missing Required Fields'
                );

                // Open the checklist and highlight what is still missing
                highlightChecklistMissing(checklistResult.missing);
                focusMissingInspectionPhoto(missingPhotoCodes);
                return; // Stop execution
            }

            // Rest of your save logic...
            let partsAndQuantities = null;
            if (state.cart.length > 0) {
                partsAndQuantities = state.cart.map((item) => 
                    `${item.name} - Qty: ${item.quantity}`
                                                   ).join('\n');
            }

            const techNotesValue = state.techNotes.trim() || null;
            const defectListValue = state.defectList.trim() || null;

            try {
                await anvil.call(
                    mainContent, 
                    'storeTechDetails', 
                    state.activeReg,
                    techNotesValue, 
                    defectListValue, 
                    partsAndQuantities,
                    state.selectedTechnician,
                    signature,
                    checklistResult.list,
                    inspectionImagePayload
                );

                await customAlert(
                    `Details have been saved successfully for JobCard ${state.activeReg}`,
                    ' Success'
                );

                // Clear state
                resetChecklist();
                state.activeReg = null;
                state.cart = [];
                state.techNotes = '';
                state.defectList = '';
                state.partsSearchQuery = '';
                state.customerResponse = '';
                state.approvedParts = '';
                state.selectedTechnician = '';
                state.signatureData = '';
                state.collapseOpen = false;
                state.dataLoadedForReg = null;
                state.cameFromWorkDone = false;
                state.inspectionPhotos = null;

                cartCount.innerText = 0;
                cartCount.classList.add('hidden');

                await loadActiveServices();
                clearNavigationHistory();
                clearSignature();
                state.currentView = 'home';
                render();

            } catch (error) {
                console.error('Error saving parts details:', error);

                let errorMessage = 'Failed to save details. Please try again.';
                if (error && error.message) {
                    errorMessage = error.message;
                } else if (error && error.args && error.args.length > 0) {
                    errorMessage = error.args.join(' ');
                } else if (typeof error === 'string') {
                    errorMessage = error;
                }

                await customAlert(errorMessage, '❌ Error');
            }
        };

        window.savePartsDetails = async () => {
            const saveButton = document.getElementById('save-details-button');
            if (saveButton && saveButton.disabled) return;

            setSaveDetailsButtonLoading(true, saveButton);
            try {
                await savePartsDetailsHandler();
            } finally {
                setSaveDetailsButtonLoading(false, saveButton);
            }
        };

        window.saveWorkDoneFromTab = async () => {
            const textarea = document.getElementById('workdone-textarea');
            const workDoneText = textarea ? textarea.value.trim() : '';

            if (!workDoneText) {
                await customAlert('Please enter the work done details before saving.', 'Work Done Required');
                return;
            }

            try {
                await anvil.call(mainContent, 'save_work_done', state.activeReg, workDoneText);

                const service = state.activeServices.find(s => s.jobcardref === state.activeReg);
                if (service) {
                    service.workDone = workDoneText;
                    service.status = 'Completed';
                }

                await customAlert(
                    `Work done has been saved successfully for JobCard ${state.activeReg}`,
                    ' Success'
                );

                state.currentWorkDoneReg = null;

                // Reload active services to get updated data
                await loadActiveServices();

                clearNavigationHistory();
                // Clear Cart
                state.cart=[];
                state.currentView = 'home';
                render();    

            } catch (err) {
                console.error(err);
                await customAlert(
                    'Failed to save work done. Please ensure the server is up and running.',
                    '❌ Error'
                );
            }
        };

        window.addToCart = (name, index) => {
            const qtyInput = document.getElementById(`qty-${index}`);
            const quantity = parseFloat(qtyInput?.value) || 1;

            if (quantity <= 0) {
                customAlert('Please enter a valid quantity greater than 0.', 'Invalid Quantity');
                return;
            }

            const item = state.parts.find(p => p.name === name);
            if (!item) return;

            const existingItemIndex = state.cart.findIndex(c => c.name === item.name);

            if (existingItemIndex > -1) {
                state.cart[existingItemIndex].quantity += quantity;
            } else {
                state.cart.push({
                    name: item.name,
                    category: item.category,
                    partNo: item.partNo,
                    quantity: quantity
                });
            }

            if (qtyInput) qtyInput.value = '1';

            // Update badge and display without full re-render
            updateCartBadgeOnly();
            
            // Correct view check: 'Request Parts' instead of 'request-parts'
            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            } else {
                render();
            }
        };

        window.updateCartQuantity = (index, newQuantity) => {
            const qty = parseFloat(newQuantity);

            if (isNaN(qty) || qty <= 0) {
                customAlert('Please enter a valid quantity greater than 0.', 'Invalid Quantity');
                document.getElementById(`cart-qty-${index}`).value = state.cart[index].quantity;
                return;
            }

            state.cart[index].quantity = qty;
            render();
        };

        window.removeFromCart = (i) => { 
            state.cart.splice(i, 1);
            state.editingCartIndex = null; // reset any in-progress edit to avoid stale index references

            // Update the badge count immediately
            updateCartBadgeOnly();

            // Update UI without a refresh if we are on the Request Parts tab
            // FIXED: Corrected view name from 'request-parts' to 'Request Parts'
            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            } else {
                render();
            }
        };

        //  NEW: Puts a Requested Parts row into inline-edit mode
        window.editCartItem = (i) => {
            if (!state.cart[i]) return;
            state.editingCartIndex = i;

            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            } else {
                render();
            }

            // Focus the quantity input for a smoother editing experience
            const input = document.getElementById(`requested-part-qty-${i}`);
            if (input) {
                input.focus();
                input.select();
            }
        };

        //  NEW: Cancels inline-edit mode without saving changes
        window.cancelCartItemEdit = () => {
            state.editingCartIndex = null;

            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            } else {
                render();
            }
        };

        //  NEW: Saves the edited quantity for a Requested Parts row
        window.saveCartItemEdit = (i) => {
            const input = document.getElementById(`requested-part-qty-${i}`);
            const qty = input ? parseFloat(input.value) : NaN;

            if (!input || isNaN(qty) || qty <= 0) {
                customAlert('Please enter a valid quantity greater than 0.', 'Invalid Quantity');
                return;
            }

            state.cart[i].quantity = qty;
            state.editingCartIndex = null;

            // Update the badge count immediately
            updateCartBadgeOnly();

            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            } else {
                render();
            }
        };

        window.goToHome = goToHome;

        window.setSearchFilter = (f) => { 
            state.activeSearchFilter = f; 
            render(); 
        };

        window.clearStats = async () => {
            const confirmed = await customConfirm(
                'Are you sure you want to clear all session data? This cannot be undone.',
                'Clear Session Data'
            );
            if (confirmed) {
                state.orderHistory = [];
                renderAdmin();
            }
        };

        window.filterByStatus = (s) => {
            const wasHistoryOpen = state.serviceHistoryOpen;
            if (wasHistoryOpen) {
                resetServiceHistoryState();
            }
            state.currentStatusFilter = (!wasHistoryOpen && state.currentStatusFilter === s) ? 'all' : s;

            if (wasHistoryOpen) {
                render();
                return;
            }
            
            // Update button states
            const buttons = document.querySelectorAll('.btn-status');
            buttons.forEach(btn => {
                const btnText = btn.textContent.trim();
                if (btnText === s) {
                    btn.classList.toggle('active-filter');
                } else {
                    btn.classList.remove('active-filter');
                }
            });
            
            // Update the table
            updateServiceTable();
        };

        window.openServiceHistory = () => {
            if (state.serviceHistoryOpen) {
                resetServiceHistoryState();
                render();
                return;
            }
            resetServiceHistoryState();
            state.serviceHistoryOpen = true;
            render();
            const regInput = document.getElementById('service-history-reg-input');
            if (regInput) regInput.focus();
        };

        window.searchServiceHistory = searchServiceHistory;
        window.openServiceHistoryInspection = openServiceHistoryInspection;
        window.closeServiceHistoryInspection = closeServiceHistoryInspection;

        window.openParts = (reg) => { 
            if (state.activeReg !== reg) {
                state.cart = [];
                state.techNotes = '';
                state.defectList = '';
                state.partsSearchQuery = '';
                state.customerResponse = '';
                state.approvedParts = '';
                state.selectedTechnician = '';
                state.signatureData = '';
                clearSignaturePad()
                cartCount.innerText = 0;
                cartCount.classList.add('hidden');
                
                //  Reset data loaded flag to allow fresh data load
                state.dataLoadedForReg = null;
            }
            
            //  Mark that we're NOT coming from Work Done
            state.cameFromWorkDone = false;
            
            pushNavigation('Request Parts', { activeReg: reg, activePartsTab: 'request' });
        };

        window.openWorkDone = (reg) => {
            if (state.activeReg !== reg) {
                state.cart = [];
                state.techNotes = '';
                state.defectList = '';
                state.partsSearchQuery = '';
                state.customerResponse = '';
                state.approvedParts = '';
                state.selectedTechnician = '';
                state.signatureData = '';
                
                cartCount.innerText = 0;
                cartCount.classList.add('hidden');
                
                //  Reset data loaded flag to allow fresh data load
                state.dataLoadedForReg = null;
            }
            
            //  Mark that we're coming from Work Done
            state.cameFromWorkDone = true;
            
            pushNavigation('Request Parts', { activeReg: reg, activePartsTab: 'workdone' });
        };

        window.cancelWorkDone = () => {
            state.currentWorkDoneReg = null;
            state.currentView = 'home';
            render();
        };

        window.saveWorkDone = async () => {
            const textarea = document.getElementById('work-done-textarea');
            const workDoneText = textarea.value.trim();

            if (!workDoneText) {
                await customAlert('Please enter the work done details before saving.', 'Work Done Required');
                return;
            }

            try {
                await anvil.call(mainContent, 'save_work_done', state.currentWorkDoneReg, workDoneText);

                const service = state.activeServices.find(s => s.jobcardref === state.currentWorkDoneReg);
                if (service) {
                    service.workDone = workDoneText;
                    service.status = 'Completed';
                }

                await customAlert(
                    `Work done has been saved successfully for jobcard reference ${state.currentWorkDoneReg}`,
                    ' Success'
                );

                state.currentWorkDoneReg = null;
                
                // Reload active services to get updated data
                await loadActiveServices();
                
                clearNavigationHistory();
                state.currentView = 'home';
                render();

            } catch (err) {
                console.error(err);
                await customAlert(
                    'Failed to save work done. Please ensure the server is up and running.',
                    '❌ Error'
                );
            }
        };

        window.clearPartsSearch = () => {
            state.partsSearchQuery = '';
            renderRequestParts();
        };

        window.clearSignaturePad = () => {
            clearSignature();
        };

        window.toggleCollapse = () => {
            const content = document.getElementById('collapse-content');
            const icon = document.getElementById('collapse-icon');
            const button = document.getElementById('collapse-toggle');

            if (content.style.display === 'none') {
                content.style.display = 'block';
                state.collapseOpen = true;
                button.style.background = 'linear-gradient(135deg, rgba(71, 85, 105, 0.8) 0%, rgba(51, 65, 85, 0.8) 100%)';
                if (icon) {
                    icon.style.transform = 'rotate(180deg)';
                }
                initSignaturePad();
            } else {
                getSignatureData();
                content.style.display = 'none';
                state.collapseOpen = false;
                button.style.background = 'linear-gradient(135deg, rgba(51, 65, 85, 0.8) 0%, rgba(30, 41, 59, 0.8) 100%)';
                if (icon) {
                    icon.style.transform = 'rotate(0deg)';
                }
            }

            lucide.createIcons();
        };

        // ---- Inspection checklist handlers ----
        window.toggleChecklist = async () => {
            const card = document.getElementById('checklist-card');
            if (!card) return;
            state.checklistOpen = !state.checklistOpen;
            card.classList.toggle('open', state.checklistOpen);
            const btn = document.getElementById('checklist-toggle');
            if (btn) btn.setAttribute('aria-expanded', state.checklistOpen ? 'true' : 'false');
            if (state.checklistOpen) {
                try {
                    await loadSavedInspectionPhotoPreviews();
                } catch (error) {
                    console.error('Could not load saved inspection photo previews:', error);
                    showToast('Saved inspection photo previews could not be loaded.', 'error');
                }
            }
        };

        window.setChecklistAll = (checked) => {
            const cl = getChecklist();
            CHECKLIST_SECTIONS.forEach(section => {
                section.items.forEach((_, i) => {
                    const id = checklistItemId(section, i);
                    cl.checks[id] = checked;
                    const box = document.getElementById('cl-item-' + id);
                    if (box) {
                        box.checked = checked;
                        if (checked && box.parentElement) box.parentElement.classList.remove('cl-missing');
                    }
                });
            });
            persistChecklist();
            refreshChecklistUI();
        };

        function setSaveDetailsButtonLoading(isLoading, button) {
            const saveButton = button || document.getElementById('save-details-button');
            if (!saveButton) return;

            saveButton.disabled = isLoading;
            saveButton.setAttribute('aria-busy', String(isLoading));
            saveButton.classList.toggle('is-loading', isLoading);
            const label = saveButton.querySelector('[data-save-details-label]');
            if (label) label.textContent = isLoading ? 'Saving...' : 'Save Details';
        }

        // Delegated so they survive every re-render of the parts tab
        mainContent.addEventListener('change', (e) => {
            const target = e.target;
            if (!(target instanceof HTMLInputElement)) return;

            if (target.dataset.inspectionPhoto) {
                stageInspectionPhotoUpload(target);
            } else if (target.dataset.clItem) {
                getChecklist().checks[target.dataset.clItem] = target.checked;
                if (target.parentElement) target.parentElement.classList.remove('cl-missing');
                persistChecklist();
                refreshChecklistUI();
            } else if (target.dataset.clSection) {
                const section = CHECKLIST_SECTIONS.find(s => s.id === target.dataset.clSection);
                if (!section) return;
                const cl = getChecklist();
                section.items.forEach((_, i) => {
                    const id = checklistItemId(section, i);
                    cl.checks[id] = target.checked;
                    const box = document.getElementById('cl-item-' + id);
                    if (box) {
                        box.checked = target.checked;
                        if (target.checked && box.parentElement) box.parentElement.classList.remove('cl-missing');
                    }
                });
                persistChecklist();
                refreshChecklistUI();
            }
        });

        mainContent.addEventListener('input', (e) => {
            const target = e.target;
            if (target instanceof HTMLInputElement && target.dataset.clField) {
                if (target.dataset.clDecimal === 'true') {
                    // Allow only digits and a single decimal point
                    let cleaned = target.value.replace(/[^0-9.]/g, '');
                    const parts = cleaned.split('.');
                    if (parts.length > 2) {
                        cleaned = parts[0] + '.' + parts.slice(1).join('');
                    }
                    if (target.value !== cleaned) {
                        target.value = cleaned;
                    }
                }
                getChecklist().fields[target.dataset.clField] = target.value;
                if (target.value.trim()) target.classList.remove('cl-missing');
                persistChecklist();
            }
        });

        // Button listeners
        backBtn.onclick = () => {
            popNavigation();
        };
        
        cartBtn.onclick = () => { 
            openCheckoutModal();
        };
        
        logoutBtn.onclick = async () => {
            const confirmed = await customConfirm(
                'Are you sure you want to logout? Any unsaved changes will be lost.',
                'Logout Confirmation'
            );
            
            if (confirmed) {
                try {
                    await anvil.call(mainContent, 'logoutUser');
                    // Optionally reload the page or redirect after logout
                    window.location.reload();
                } catch (err) {
                    console.error('Logout error:', err);
                    await customAlert(
                        'Failed to logout. Please try again.',
                        '❌ Error'
                    );
                }
            }
        };
        
        homeFooterBtn.onclick = goToHome;

        adminTrigger.onclick = () => {
            state.adminClicks++;
            clearTimeout(state.adminTimeout);
            if (state.adminClicks === 5) {
                state.adminClicks = 0;
                state.currentView = 'admin';
                render();
            } else {
                state.adminTimeout = setTimeout(() => { 
                    state.adminClicks = 0; 
                }, 2000);
            }
        };

        window.onscroll = () => {
            backToTopBtn.className = window.scrollY > 300 ? 'visible-fade' : 'hidden-fade';
        };

        backToTopBtn.onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' });

        window.addEventListener('resize', () => {
            if (signaturePadInstance) {
                signaturePadInstance.resize();
            }
        });

        window.openPartsModal = openPartsModal;
        window.closePartsModal = closePartsModal;
        window.openCheckoutModal = openCheckoutModal;
        window.closeCheckoutModal = closeCheckoutModal;

        window.updateCartQuantityFromModal = (index, value) => {
            const qty = parseFloat(value);
            if (qty > 0) {
                state.cart[index].quantity = qty;
                
                // Update cart count display
                const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
                cartCount.innerText = Math.round(totalQuantity);
                
                // Refresh modal to show updated total
                const currentModal = document.getElementById('checkout-modal-overlay');
                if (currentModal) {
                    closeCheckoutModal();
                    setTimeout(() => openCheckoutModal(), 50);
                }
            }
        };

        window.removeFromCartFromModal = (index) => {
            state.cart.splice(index, 1);
            
            // Update cart count display
            if (state.cart.length === 0) {
                cartCount.classList.add('hidden');
            } else {
                const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
                cartCount.innerText = Math.round(totalQuantity);
            }
            
            // Refresh modal
            const currentModal = document.getElementById('checkout-modal-overlay');
            if (currentModal) {
                closeCheckoutModal();
                setTimeout(() => openCheckoutModal(), 50);
            }
        };

        window.selectModalCategory = (id) => {
            const resultsContainer = document.getElementById('modal-parts-results');
            if (resultsContainer) {
                resultsContainer.innerHTML = renderModalCategoryParts(id);
                lucide.createIcons();
            }
        };

        window.backToModalCategories = () => {
            state.partsSearchQuery = '';
            const searchInput = document.getElementById('modal-parts-search');
            if (searchInput) searchInput.value = '';
            updateModalPartsResults();
        };

        window.clearModalPartsSearch = () => {
            state.partsSearchQuery = '';
            const searchInput = document.getElementById('modal-parts-search');
            if (searchInput) searchInput.value = '';
            updateModalPartsResults();
        };

        window.addToCartFromModal = (name, inputId) => {
            const qtyInput = document.getElementById(inputId);
            const quantity = parseFloat(qtyInput?.value) || 1;

            if (quantity <= 0) {
                customAlert('Please enter a valid quantity greater than 0.', 'Invalid Quantity');
                return;
            }

            const item = state.parts.find(p => p.name === name);
            if (!item) return;

            const existingItemIndex = state.cart.findIndex(c => c.name === item.name);

            if (existingItemIndex > -1) {
                state.cart[existingItemIndex].quantity += quantity;
            } else {
                state.cart.push({
                    name: item.name,
                    category: item.category,
                    partNo: item.partNo,
                    quantity: quantity
                });
            }

            if (qtyInput) qtyInput.value = '1';

            // Update cart count display
            const totalQuantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
            cartCount.innerText = Math.round(totalQuantity);
            cartCount.classList.remove('hidden');

            // Update modal cart summary
            updateModalCartSummary();
            
            // If we're on the parts request tab, update the main display in real-time
            // FIXED: Corrected view name from 'request-parts' to 'Request Parts'
            if (state.currentView === 'Request Parts' && state.activePartsTab === 'request') {
                updatePartsListDisplay();
            }
        };
    }

    // ===========================
    // INITIALIZATION
    // ===========================

    init();
})();