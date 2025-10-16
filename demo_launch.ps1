# LocalStack Demo Launcher
# Orchestrates the complete demo environment

# Set encoding to UTF-8 for the entire session
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "==================================="
Write-Host "LocalStack Demo - Environment Setup"
Write-Host "==================================="
Write-Host ""

# Add Windows API for window positioning
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WindowHelper {
    [DllImport("user32.dll")]
    public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
}
"@

# Function to open new terminal with command and position it
function Start-TerminalWithCommand {
    param (
        [string]$Title,
        [string]$Command,
        [int]$X = 0,
        [int]$Y = 0,
        [int]$Width = 800,
        [int]$Height = 600
    )
    Write-Host "Opening terminal: $Title at position ($X, $Y)"

    # Start the process and get the handle
    $process = Start-Process powershell -ArgumentList "-NoExit", "-Command", "Write-Host '$Title' -ForegroundColor Cyan; Write-Host ''; $Command" -PassThru

    # Wait longer for window to appear and get proper handle
    Start-Sleep -Seconds 2

    # Refresh to get the main window handle
    $process.Refresh()

    # Try multiple times to position (window might not be ready immediately)
    for ($i = 0; $i -lt 5; $i++) {
        if ($process.MainWindowHandle -ne [IntPtr]::Zero) {
            # Position the window (SWP_NOZORDER = 0x0004, SWP_SHOWWINDOW = 0x0040)
            $result = [WindowHelper]::SetWindowPos($process.MainWindowHandle, [IntPtr]::Zero, $X, $Y, $Width, $Height, 0x0044)
            if ($result) {
                Write-Host "  Positioned successfully" -ForegroundColor Green
                break
            }
        }
        Start-Sleep -Milliseconds 500
        $process.Refresh()
    }

    return $process
}

# Get screen dimensions (assumes 1920x1080, adjust as needed)
$screenWidth = 1920
$screenHeight = 1080
$windowWidth = 950
$windowHeight = 500

# Calculate positions for grid layout (2x2 grid)
$topLeft = @{ X = 0; Y = 0 }
$topRight = @{ X = $windowWidth; Y = 0 }
$bottomLeft = @{ X = 0; Y = $windowHeight }
$bottomRight = @{ X = $windowWidth; Y = $windowHeight }

# 1. Launch LocalStack (Top Left)
Write-Host "[1/5] Launching LocalStack..." -ForegroundColor Green
Start-TerminalWithCommand -Title "LocalStack Container" -Command "localstack start" `
    -X $topLeft.X -Y $topLeft.Y -Width $windowWidth -Height $windowHeight
Start-Sleep -Seconds 5

# Wait for LocalStack to be ready
Write-Host "Waiting for LocalStack to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# 2. Deploy Tinybird configuration
Write-Host "[2/5] Deploying Tinybird configuration..." -ForegroundColor Green
tb deploy
tb deployment promote --wait

# 3. Launch S3 Pipeline in new terminal (Top Right)
Write-Host "[3/5] Launching S3 Test Pipeline..." -ForegroundColor Green
$pipelineCommand = @"
Write-Host 'Starting S3 Test Pipeline...' -ForegroundColor Cyan
python -m localstack_demo.pipeline.unified_test_pipeline ``
    --scenario demo ``
    --operations 25 ``
    --keep-buckets ``
    --container localstack-main
"@
Start-TerminalWithCommand -Title "S3 Test Pipeline" -Command $pipelineCommand `
    -X $topRight.X -Y $topRight.Y -Width $windowWidth -Height $windowHeight
Start-Sleep -Seconds 3

# 4. Launch S3 Bucket Viewer in new terminal (Bottom Left)
Write-Host "[4/5] Launching S3 Bucket Viewer..." -ForegroundColor Green
$viewerCommand = @"
Write-Host 'Starting S3 Bucket Viewer on http://localhost:5000' -ForegroundColor Cyan
python -m localstack_demo.viewer.s3_viewer
"@
Start-TerminalWithCommand -Title "S3 Bucket Viewer" -Command $viewerCommand `
    -X $bottomLeft.X -Y $bottomLeft.Y -Width $windowWidth -Height $windowHeight
Start-Sleep -Seconds 3

# 5. Open Tinybird UI in browser
Write-Host "[5/5] Opening Tinybird UI..." -ForegroundColor Green
$tinybirdUrl = "http://cloud.tinybird.co/local/7181/localstacktest"
Start-Process $tinybirdUrl

Write-Host ""
Write-Host "==================================="
Write-Host "Demo Environment Launched!" -ForegroundColor Green
Write-Host "==================================="
Write-Host ""
Write-Host "Services Running:" -ForegroundColor Cyan
Write-Host "  - LocalStack: http://localhost:4566"
Write-Host "  - S3 Viewer: http://localhost:5000"
Write-Host "  - Tinybird UI: $tinybirdUrl"
Write-Host ""

# Wait for pipeline to complete
Write-Host "Waiting for pipeline to complete (30 seconds)..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

# 6. Perform Pipeline Verification
Write-Host ""
Write-Host "==================================="
Write-Host "Pipeline Verification" -ForegroundColor Green
Write-Host "==================================="
Write-Host ""

Write-Host "[Check 1] LocalStack Container Status" -ForegroundColor Cyan
docker ps | Select-String localstack

Write-Host ""
Write-Host "[Check 2] Tinybird Raw Logs Count" -ForegroundColor Cyan
try {
    $env:PYTHONIOENCODING = "utf-8"
    $rawLogsResult = tb sql "SELECT count() as total FROM localstack_raw_logs" 2>&1 | Out-String
    $rawLogsCount = ($rawLogsResult -split "`n" | Select-String -Pattern '^\s*\d+\s*$' | Select-Object -Last 1).ToString().Trim()
    Write-Host "Raw logs: $rawLogsCount"
} catch {
    Write-Host "Unable to query raw logs" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "[Check 3] Tinybird Parsed Operations" -ForegroundColor Cyan
try {
    $parsedOpsResult = tb sql "SELECT count() as total FROM parsed_aws_operations WHERE aws_service != ''" 2>&1 | Out-String
    $parsedOpsCount = ($parsedOpsResult -split "`n" | Select-String -Pattern '^\s*\d+\s*$' | Select-Object -Last 1).ToString().Trim()
    Write-Host "Parsed operations: $parsedOpsCount"
} catch {
    Write-Host "Unable to query parsed operations" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "[Check 4] S3 Buckets Created" -ForegroundColor Cyan
$env:AWS_ACCESS_KEY_ID = "test"
$env:AWS_SECRET_ACCESS_KEY = "test"
$env:AWS_DEFAULT_REGION = "us-east-1"
aws --endpoint-url=http://localhost:4566 s3 ls 2>&1 | Select-String demo

Write-Host ""
Write-Host "[Check 5] Sample Parsed Operations" -ForegroundColor Cyan
tb sql "SELECT aws_service, operation, status_code, count() as cnt FROM parsed_aws_operations WHERE aws_service = 's3' GROUP BY aws_service, operation, status_code ORDER BY cnt DESC LIMIT 5"

Write-Host ""
Write-Host "==================================="
Write-Host "Verification Complete!" -ForegroundColor Green
Write-Host "==================================="
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Check S3 Viewer at http://localhost:5000"
Write-Host "  2. Check Tinybird UI for real-time data"
Write-Host "  3. Run warehouse sync: python -m localstack_demo.warehouse.manager"
Write-Host ""
Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
