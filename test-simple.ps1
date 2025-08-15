# Test API Socialify AI avec GROQ Fallback
Write-Host "Test API Socialify AI avec GROQ Fallback" -ForegroundColor Cyan
Write-Host "=" * 50 -ForegroundColor Cyan

$BaseUrl = "http://localhost:8080"

# Test 1: Health Check
Write-Host "`n1. Health Check" -ForegroundColor Green
$health = Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get
Write-Host "   Status: $($health.status)" -ForegroundColor Yellow
Write-Host "   Methode: $($health.prediction_method)" -ForegroundColor Yellow
Write-Host "   GROQ: $($health.groq_available)" -ForegroundColor Yellow

# Test 2: Model Info
Write-Host "`n2. Model Info" -ForegroundColor Green
$modelInfo = Invoke-RestMethod -Uri "$BaseUrl/model-info" -Method Get
Write-Host "   Modele: $($modelInfo.model_name)" -ForegroundColor Yellow
Write-Host "   Version: $($modelInfo.version)" -ForegroundColor Yellow

# Test 3: Predictions
Write-Host "`n3. Test Predictions" -ForegroundColor Green

$messages = @(
    "URGENT: Client meeting moved to 2PM today!",
    "Happy birthday! Hope you have a great day!",
    "Weekly team status report attached"
)

foreach ($msg in $messages) {
    Write-Host "   Message: $($msg.Substring(0, [Math]::Min(40, $msg.Length)))..." -ForegroundColor Gray
    $body = @{ text = $msg } | ConvertTo-Json
    $result = Invoke-RestMethod -Uri "$BaseUrl/predict" -Method Post -Body $body -ContentType "application/json"
    Write-Host "   -> Priorite: $($result.priority) (confiance: $($result.confidence))" -ForegroundColor Yellow
}

Write-Host "`nTests termines avec succes!" -ForegroundColor Green
