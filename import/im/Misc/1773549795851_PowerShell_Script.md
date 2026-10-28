---
id: "1773549795851"
title: "PowerShell Script"
content_type: "markdown"
imported_from: "markdown"
imported_at: "2026-03-23T02:06:21.222Z"
modified: "2026-06-04T08:46:17.310033"
---

# PowerShell Script

## Metadata
- **ID:** 1773549795851
- **Language:** Not specified
- **Created:** 15.03.2026, 10:43:15
- **Updated:** 15.03.2026, 10:43:15

## Content
[POWERSHELL_START]
# Chat Session Resources Check
Write-Host "=== CHAT SESSION RESOURCES ANALYSIS ===" -ForegroundColor Cyan

# Current context length (approximate values)
$contextLength = 14500
$contextLimit = 16000
$tokensUsed = 8200
$tokenLimit = 10000

# Usage percentage calculation
$contextUsagePercent = [math]::Round(($contextLength / $contextLimit) * 100, 1)
$tokensUsagePercent = [math]::Round(($tokensUsed / $tokenLimit) * 100, 1)

Write-Host "CONTEXT STATUS:" -ForegroundColor Yellow
Write-Host "Current length: $contextLength tokens" -ForegroundColor White
Write-Host "Context limit: $contextLimit tokens" -ForegroundColor White
Write-Host "Used: $contextUsagePercent%" -ForegroundColor $(if ($contextUsagePercent -gt 85) { "Red" } elseif ($contextUsagePercent -gt 70) { "Yellow" } else { "Green" })

Write-Host "`nTOKENS STATUS:" -ForegroundColor Yellow
Write-Host "Tokens used: $tokensUsed" -ForegroundColor White
Write-Host "Session limit: $tokenLimit tokens" -ForegroundColor White
Write-Host "Used: $tokensUsagePercent%" -ForegroundColor $(if ($tokensUsagePercent -gt 85) { "Red" } elseif ($tokensUsagePercent -gt 70) { "Yellow" } else { "Green" })

Write-Host "`nRESOURCES ASSESSMENT:" -ForegroundColor Magenta

if ($contextUsagePercent -ge 90 -or $tokensUsagePercent -ge 90) {
    Write-Host "CRITICAL LEVEL!" -ForegroundColor Red
    Write-Host "Recommended to end session and create backup" -ForegroundColor Red
}
elseif ($contextUsagePercent -ge 75 -or $tokensUsagePercent -ge 75) {
    Write-Host "HIGH USAGE LEVEL" -ForegroundColor Yellow
    Write-Host "Recommended to plan session completion" -ForegroundColor Yellow
}
else {
    Write-Host "NORMAL LEVEL" -ForegroundColor Green
    Write-Host "Sufficient resources to continue work" -ForegroundColor Green
}

Write-Host "`nRECOMMENDATIONS:" -ForegroundColor Cyan
Write-Host "- At 85% - start preparing for backup" -ForegroundColor White
Write-Host "- At 90%+ - perform backup and end session" -ForegroundColor White
Write-Host "- Regularly save important instructions" -ForegroundColor White

# Remaining resources calculation
$contextRemaining = $contextLimit - $contextLength
$tokensRemaining = $tokenLimit - $tokensUsed

Write-Host "`nREMAINING RESOURCES:" -ForegroundColor Green
Write-Host "Context: $contextRemaining tokens ($([math]::Round(($contextRemaining/$contextLimit)*100, 1))% free)" -ForegroundColor White
Write-Host "Tokens: $tokensRemaining tokens ($([math]::Round(($tokensRemaining/$tokenLimit)*100, 1))% free)" -ForegroundColor White
[POWERSHELL_END]

---
*Exported from Instruction Export Module 17.03.2026, 10:20:49*
