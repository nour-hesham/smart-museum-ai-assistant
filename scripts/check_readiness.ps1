param(
    [int]$TimeoutSeconds = 300,
    [int]$PollSeconds = 5
)

$ErrorActionPreference = "Stop"
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$lastResponse = $null

while ((Get-Date) -lt $deadline) {
    try {
        $lastResponse = Invoke-RestMethod `
            -Uri "http://127.0.0.1:8000/api/readiness" `
            -Method Get `
            -TimeoutSec 15

        $lastResponse | ConvertTo-Json -Depth 8
        if ($lastResponse.ready) {
            Write-Host "Required readiness checks passed."
            exit 0
        }
    }
    catch {
        Write-Host "Backend/readiness endpoint is not available yet: $($_.Exception.Message)"
    }

    Start-Sleep -Seconds $PollSeconds
}

if ($null -ne $lastResponse) {
    $lastResponse | ConvertTo-Json -Depth 8
}
throw "Required readiness checks did not pass within $TimeoutSeconds seconds."
