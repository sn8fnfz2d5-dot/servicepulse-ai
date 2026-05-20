document.addEventListener('DOMContentLoaded', () => {
    // Flag for development
    const DEMO_MODE = true;

    const DEMO_RESPONSE = {
        success: true,
        summary: {
            total_ros: 47,
            health_score: 62,
            risk_distribution: { low: 12, medium: 18, high: 12, critical: 5 },
            alerts_total: 47
        },
        categories: {
            aged_ros: {
                title: "Aged ROs",
                count: 12,
                severity: "high",
                severity_color: "#f97316",
                icon: "🕐",
                description: "Repair orders open longer than 3 days without resolution",
                items: [
                    { ro: "RO-1042", advisor: "Mike Smith", technician: "John Davis", age_days: 14, last_update: "2024-01-15", status: "Waiting on parts - transmission", customer: "Acme Fleet Services", severity: "critical" },
                    { ro: "RO-1038", advisor: "Sarah Chen", technician: "Robert Kim", age_days: 9, last_update: "2024-01-19", status: "Customer declined estimate", customer: "Laura Martinez", severity: "high" },
                    { ro: "RO-1045", advisor: "Mike Smith", technician: "David Wilson", age_days: 7, last_update: "2024-01-20", status: "Parts ordered, ETA unknown", customer: "James Wilson", severity: "high" },
                    { ro: "RO-1035", advisor: "Tom Richards", technician: "Alex Garcia", age_days: 6, last_update: "2024-01-21", status: "Awaiting customer approval", customer: "Parker Industries", severity: "medium" },
                    { ro: "RO-1040", advisor: "Sarah Chen", technician: "Lisa Park", age_days: 5, last_update: "2024-01-22", status: "Diagnostic completed", customer: "Elite Auto Group", severity: "medium" },
                    { ro: "RO-1033", advisor: "Tom Richards", technician: "John Davis", age_days: 4, last_update: "2024-01-23", status: "In queue for bay 3", customer: "Riverside Motors", severity: "medium" },
                    { ro: "RO-1047", advisor: "Mike Smith", technician: "Robert Kim", age_days: 4, last_update: "2024-01-23", status: "Minor repairs in progress", customer: "David Chen", severity: "low" },
                    { ro: "RO-1039", advisor: "Sarah Chen", technician: "David Wilson", age_days: 3, last_update: "2024-01-24", status: "Oil change completed, waiting pickup", customer: "Susan Park", severity: "low" },
                    { ro: "RO-1037", advisor: "Tom Richards", technician: "Lisa Park", age_days: 3, last_update: "2024-01-24", status: "Brake service in progress", customer: "Tom Bradley", severity: "low" },
                    { ro: "RO-1043", advisor: "Mike Smith", technician: "Alex Garcia", age_days: 3, last_update: "2024-01-24", status: "Tire rotation done", customer: "Nancy Drew", severity: "low" }
                ]
            },
            stalled_vehicles: {
                title: "Stalled Vehicles",
                count: 7,
                severity: "high",
                severity_color: "#f97316",
                icon: "🚗",
                description: "Vehicles with no status update in 3+ days or marked as stalled",
                items: [
                    { ro: "RO-1042", advisor: "Mike Smith", technician: "John Davis", age_days: 14, last_update: "2024-01-15", status: "Waiting on parts - transmission", customer: "Acme Fleet Services", severity: "critical" },
                    { ro: "RO-1031", advisor: "Tom Richards", technician: "Alex Garcia", age_days: 10, last_update: "2024-01-17", status: "Stalled - awaiting diagnostic", customer: "Westside Auto", severity: "critical" },
                    { ro: "RO-1044", advisor: "Sarah Chen", technician: "Lisa Park", age_days: 8, last_update: "2024-01-19", status: "No update provided", customer: "Mike Johnson", severity: "high" },
                    { ro: "RO-1036", advisor: "Mike Smith", technician: "Robert Kim", age_days: 6, last_update: "2024-01-22", status: "Customer unresponsive", customer: "Diana Prince", severity: "high" },
                    { ro: "RO-1041", advisor: "Tom Richards", technician: "David Wilson", age_days: 5, last_update: "2024-01-22", status: "Waiting on special order part", customer: "Bruce Wayne", severity: "medium" }
                ]
            },
            overloaded_techs: {
                title: "Overloaded Technicians",
                count: 3,
                severity: "medium",
                severity_color: "#eab308",
                icon: "🔧",
                description: "Technicians with excessive open ROs or flagged workload",
                items: [
                    { ro: "Multiple", advisor: "Various", technician: "John Davis", age_days: "-", last_update: "-", status: "9 open ROs assigned", customer: "-", severity: "high" },
                    { ro: "Multiple", advisor: "Various", technician: "David Wilson", age_days: "-", last_update: "-", status: "8 open ROs assigned", customer: "-", severity: "medium" },
                    { ro: "Multiple", advisor: "Various", technician: "Alex Garcia", age_days: "-", last_update: "-", status: "7 open ROs, 3 flagged as complex", customer: "-", severity: "medium" }
                ]
            },
            advisor_carryover: {
                title: "Advisor Carryover Issues",
                count: 4,
                severity: "medium",
                severity_color: "#eab308",
                icon: "📋",
                description: "Advisors with high percentage of ROs carried over day-over-day",
                items: [
                    { ro: "RO-1042, RO-1035, RO-1045", advisor: "Mike Smith", technician: "Various", age_days: "-", last_update: "-", status: "68% carryover rate - 13 of 19 ROs", customer: "-", severity: "high" },
                    { ro: "RO-1040, RO-1038", advisor: "Sarah Chen", technician: "Various", age_days: "-", last_update: "-", status: "45% carryover rate - 5 of 11 ROs", customer: "-", severity: "medium" }
                ]
            },
            missing_recommendations: {
                title: "Missing Recommendations",
                count: 8,
                severity: "medium",
                severity_color: "#eab308",
                icon: "💡",
                description: "ROs where status notes suggest missed upsell or recommendation opportunities",
                items: [
                    { ro: "RO-1034", advisor: "Sarah Chen", technician: "Robert Kim", age_days: 2, last_update: "2024-01-25", status: "Oil change only - 60k mi service due", customer: "Hannah Montana", severity: "medium" },
                    { ro: "RO-1046", advisor: "Mike Smith", technician: "Alex Garcia", age_days: 1, last_update: "2024-01-26", status: "Tire replacement - brake inspection not performed", customer: "Chris Evans", severity: "medium" },
                    { ro: "RO-1030", advisor: "Tom Richards", technician: "Lisa Park", age_days: 2, last_update: "2024-01-25", status: "Battery replacement - no charging system test", customer: "Tony Stark", severity: "low" }
                ]
            },
            parts_delays: {
                title: "Parts Delay Concerns",
                count: 5,
                severity: "high",
                severity_color: "#f97316",
                icon: "📦",
                description: "Repair orders flagged as waiting on parts",
                items: [
                    { ro: "RO-1042", advisor: "Mike Smith", technician: "John Davis", age_days: 14, last_update: "2024-01-15", status: "Waiting on transmission - ETA unknown", customer: "Acme Fleet Services", severity: "critical" },
                    { ro: "RO-1041", advisor: "Tom Richards", technician: "David Wilson", age_days: 5, last_update: "2024-01-22", status: "Special order part - 5+ days", customer: "Bruce Wayne", severity: "high" },
                    { ro: "RO-1045", advisor: "Mike Smith", technician: "David Wilson", age_days: 7, last_update: "2024-01-20", status: "Parts ordered, no ETA", customer: "James Wilson", severity: "high" }
                ]
            },
            high_risk_customers: {
                title: "High-Risk Customer Situations",
                count: 4,
                severity: "critical",
                severity_color: "#ef4444",
                icon: "⚠️",
                description: "Customers with aged ROs and no recent communication - churn risk",
                items: [
                    { ro: "RO-1042", advisor: "Mike Smith", technician: "John Davis", age_days: 14, last_update: "2024-01-15", status: "No customer contact in 7 days", customer: "Acme Fleet Services", severity: "critical" },
                    { ro: "RO-1031", advisor: "Tom Richards", technician: "Alex Garcia", age_days: 10, last_update: "2024-01-17", status: "Customer not notified of delay", customer: "Westside Auto", severity: "critical" },
                    { ro: "RO-1036", advisor: "Mike Smith", technician: "Robert Kim", age_days: 6, last_update: "2024-01-22", status: "Customer unresponsive after estimate", customer: "Diana Prince", severity: "high" }
                ]
            }
        }
    };

    // Elements
    const uploadSection = document.getElementById('upload-section');
    const loadingState = document.getElementById('loading-state');
    const dashboardSection = document.getElementById('dashboard-section');
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const browseBtn = document.getElementById('browse-btn');
    const riskSectionsContainer = document.getElementById('risk-sections-container');
    const newUploadBtn = document.getElementById('new-upload');
    const downloadReportBtn = document.getElementById('download-report');

    // Event Listeners
    browseBtn.addEventListener('click', () => fileInput.click());
    
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    // Drag and Drop
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('drag-over'), false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('drag-over'), false);
    });

    dropZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    newUploadBtn.addEventListener('click', () => {
        showView('upload');
    });

    downloadReportBtn.addEventListener('click', () => {
        window.location.href = '/api/report/download';
    });

    // Navigation
    function showView(viewName) {
        uploadSection.classList.add('hidden');
        loadingState.classList.add('hidden');
        dashboardSection.classList.add('hidden');

        if (viewName === 'upload') {
            uploadSection.classList.remove('hidden');
        } else if (viewName === 'loading') {
            loadingState.classList.remove('hidden');
        } else if (viewName === 'dashboard') {
            dashboardSection.classList.remove('hidden');
        }
    }

    // API Interaction
    async function handleFileUpload(file) {
        showView('loading');

        if (DEMO_MODE) {
            setTimeout(() => {
                renderDashboard(DEMO_RESPONSE);
                showView('dashboard');
            }, 1500);
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error('Upload failed');
            }

            const result = await response.json();
            renderDashboard(result);
            showView('dashboard');
        } catch (error) {
            console.error('Error:', error);
            alert('Upload failed. Please try again.');
            showView('upload');
        }
    }

    function renderDashboard(data) {
        // Summary
        document.getElementById('val-total-ros').textContent = data.summary.total_ros;
        document.getElementById('val-aged-ros').textContent = data.categories.aged_ros.count;
        document.getElementById('val-stalled').textContent = data.categories.stalled_vehicles.count;
        document.getElementById('val-overloaded').textContent = data.categories.overloaded_techs.count;
        document.getElementById('val-at-risk').textContent = data.categories.high_risk_customers.count;

        // Health Score
        const score = data.summary.health_score;
        document.getElementById('val-health-score').textContent = score;
        
        let statusText = "Good";
        if (score < 50) statusText = "Critical";
        else if (score < 75) statusText = "Needs Attention";
        
        document.getElementById('health-status-text').textContent = `Status: ${statusText}`;
        document.getElementById('health-summary').textContent = `Analysis complete for ${data.summary.total_ros} ROs. We found ${data.summary.alerts_total} areas requiring review.`;

        const scoreCircle = document.getElementById('health-score-circle');
        scoreCircle.className = 'score-circle';
        if (score >= 80) scoreCircle.classList.add('good');
        else if (score >= 60) scoreCircle.classList.add('fair');
        else scoreCircle.classList.add('poor');

        // Risk Sections
        riskSectionsContainer.innerHTML = '';
        const template = document.getElementById('risk-section-template');

        Object.keys(data.categories).forEach(key => {
            const category = data.categories[key];
            const clone = template.content.cloneNode(true);
            const card = clone.querySelector('.risk-card');
            
            clone.querySelector('.risk-icon').textContent = category.icon;
            clone.querySelector('.risk-title').textContent = category.title;
            
            const badge = clone.querySelector('.badge');
            badge.textContent = `${category.count} items • ${category.severity}`;
            badge.classList.add(`badge-${category.severity.toLowerCase()}`);
            if (category.severity_color) {
                // badge.style.backgroundColor = category.severity_color + '20'; // Optional adjustment
            }
            
            clone.querySelector('.risk-description').textContent = category.description;

            const tbody = clone.querySelector('.risk-items-tbody');
            category.items.forEach(item => {
                const tr = document.createElement('tr');
                // Header in HTML: RO #, Customer, Advisor, Tech, Age, Status, Last Update
                tr.innerHTML = `
                    <td><strong>${item.ro}</strong></td>
                    <td>${item.customer}</td>
                    <td>${item.advisor}</td>
                    <td>${item.technician}</td>
                    <td>${item.age_days === '-' ? '-' : item.age_days + 'd'}</td>
                    <td>${item.status}</td>
                    <td>${item.last_update}</td>
                `;
                tbody.appendChild(tr);
            });

            // Toggle logic
            const header = clone.querySelector('.risk-card-header');
            header.addEventListener('click', () => {
                card.classList.toggle('expanded');
            });

            riskSectionsContainer.appendChild(clone);
        });
    }
});
