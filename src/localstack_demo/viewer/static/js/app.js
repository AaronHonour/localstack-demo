let currentView = 'buckets';
let currentBucket = null;

async function loadBuckets() {
    const response = await fetch('/api/buckets');
    const data = await response.json();

    const lastUpdated = new Date().toLocaleTimeString();

    let html = `
        <div class="header-controls">
            <h2>S3 Buckets</h2>
            <div>
                <span class="last-updated">Last updated: ${lastUpdated}</span>
                <button class="refresh-button" onclick="refreshCurrent()">Refresh</button>
            </div>
        </div>
    `;
    html += `<div class="stats">Total Buckets: ${data.buckets.length}</div>`;
    html += '<div class="bucket-list">';

    for (const bucket of data.buckets) {
        html += `
            <div class="bucket-card" onclick="loadBucket('${bucket.name}')">
                <div class="bucket-name">${bucket.name}</div>
                <div class="bucket-info">
                    Objects: ${bucket.object_count}<br>
                    Size: ${bucket.size_human}<br>
                    Created: ${bucket.created}
                </div>
            </div>
        `;
    }
    html += '</div>';

    document.getElementById('content').innerHTML = html;
    currentView = 'buckets';
    currentBucket = null;
}

async function loadBucket(bucketName) {
    document.getElementById('content').innerHTML = '<div class="loading">Loading bucket contents...</div>';

    const response = await fetch(`/api/bucket/${bucketName}`);
    const data = await response.json();

    const lastUpdated = new Date().toLocaleTimeString();

    let html = `
        <button class="back-button" onclick="loadBuckets()">Back to Buckets</button>
        <button class="refresh-button" onclick="refreshCurrent()">Refresh</button>
        <span class="last-updated" style="margin-left: 10px;">Last updated: ${lastUpdated}</span>
        <h2>Bucket: ${bucketName}</h2>
        <div class="stats">
            Total Objects: ${data.total_objects} |
            Total Size: ${data.total_size_human}
        </div>
    `;

    if (data.objects.length > 0) {
        html += `
            <table>
                <thead>
                    <tr>
                        <th>Key</th>
                        <th>Size</th>
                        <th>Last Modified</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
        `;

        for (const obj of data.objects) {
            html += `
                <tr>
                    <td>${obj.key}</td>
                    <td>${obj.size_human}</td>
                    <td>${obj.last_modified}</td>
                    <td>
                        <a class="file-link" onclick="previewFile('${bucketName}', '${obj.key}')">Preview</a>
                    </td>
                </tr>
            `;
        }

        html += '</tbody></table>';
    } else {
        html += '<p>No objects in this bucket.</p>';
    }

    html += '<div id="preview"></div>';

    document.getElementById('content').innerHTML = html;
    currentView = 'bucket';
    currentBucket = bucketName;
}

async function previewFile(bucketName, key) {
    const response = await fetch(`/api/preview/${bucketName}/${encodeURIComponent(key)}`);
    const data = await response.json();

    if (data.error) {
        document.getElementById('preview').innerHTML = `<div class="json-preview">Error: ${data.error}</div>`;
    } else {
        document.getElementById('preview').innerHTML = `
            <h3>Preview: ${key}</h3>
            <div class="json-preview">${JSON.stringify(data.content, null, 2)}</div>
        `;
    }
}

function refreshCurrent() {
    if (currentView === 'buckets') {
        loadBuckets();
    } else if (currentView === 'bucket' && currentBucket) {
        loadBucket(currentBucket);
    }
}

// Load buckets on page load
document.addEventListener('DOMContentLoaded', function() {
    loadBuckets();
});
