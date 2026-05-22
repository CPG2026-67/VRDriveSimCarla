param(
	[string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
	[int]$PollIntervalMs = 1000,
	[int]$PostExitSettleSeconds = 8,
	[bool]$StopExistingProcesses = $true,
	[int]$StableEditorSeconds = 20,
	[int]$MaxMonitorMinutes = 8
)

$ErrorActionPreference = "Stop"

function Read-NewText {
	param(
		[Parameter(Mandatory = $true)][string]$Path,
		[Parameter(Mandatory = $true)][ref]$Position
	)

	if (-not (Test-Path -LiteralPath $Path)) {
		return ""
	}

	$fs = [System.IO.File]::Open($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
	try {
		if ($Position.Value -gt $fs.Length) {
			$Position.Value = 0
		}

		$fs.Seek($Position.Value, [System.IO.SeekOrigin]::Begin) | Out-Null
		$sr = New-Object System.IO.StreamReader($fs)
		try {
			$text = $sr.ReadToEnd()
			$Position.Value = $fs.Position
			return $text
		}
		finally {
			$sr.Dispose()
		}
	}
	finally {
		$fs.Dispose()
	}
}

function Get-ErrorLines {
	param(
		[AllowEmptyCollection()][AllowEmptyString()][string[]]$Lines
	)

	$errorLinesFound = @()
	foreach ($line in ($Lines | Where-Object { $_ -ne $null })) {
		if ([string]::IsNullOrWhiteSpace($line)) {
			continue
		}

		# Filter to actionable failures and avoid false-positive counters like "Num Already Dispatched: 507".
		if ($line -match "(?i)LogDerivedDataCache:.*RPC:.*->\s*[45]\d\d") {
			$errorLinesFound += $line
			continue
		}

		if ($line -match "(?i)Unable to bootstrap from archive") {
			$errorLinesFound += $line
			continue
		}

		if ($line -match "(?i)\b(error|fatal|exception|assert|ensure)\b") {
			if ($line -notmatch "(?i)Num Already Dispatched:\s*\d+") {
				$errorLinesFound += $line
			}
		}
	}

	return $errorLinesFound
}

$repoRootResolved = (Resolve-Path $RepoRoot).Path
$sessionStamp = Get-Date -Format "yyyyMMdd-HHmmss"
$sessionRoot = Join-Path $repoRootResolved ("Build\Logs\UnrealLaunch\" + $sessionStamp)
$null = New-Item -ItemType Directory -Path $sessionRoot -Force

$cmakeOutPath = Join-Path $sessionRoot "cmake_stdout.log"
$cmakeErrPath = Join-Path $sessionRoot "cmake_stderr.log"
$ueTailPath = Join-Path $sessionRoot "CarlaUnreal_live_tail.log"
$errorsPath = Join-Path $sessionRoot "errors_only.log"
$summaryPath = Join-Path $sessionRoot "summary.txt"

$carlaLogPath = Join-Path $repoRootResolved "Unreal\CarlaUnreal\Saved\Logs\CarlaUnreal.log"

if ($StopExistingProcesses) {
	Get-Process UnrealEditor, zenserver -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}

Write-Host "Starting launch monitor session: $sessionRoot"
Write-Host "Launching: cmake --build Build --target launch"

$launchProc = Start-Process -FilePath "cmake" `
	-ArgumentList "--build", "Build", "--target", "launch" `
	-WorkingDirectory $repoRootResolved `
	-RedirectStandardOutput $cmakeOutPath `
	-RedirectStandardError $cmakeErrPath `
	-NoNewWindow `
	-PassThru

$carlaLogPosition = 0L
$capturedErrors = New-Object System.Collections.Generic.List[string]
$monitorStart = Get-Date
$editorSeenAt = $null
$monitorStopReason = "cmake-exited"
$launchWasForceStopped = $false

if (Test-Path -LiteralPath $carlaLogPath) {
	$carlaLogPosition = (Get-Item -LiteralPath $carlaLogPath).Length
}

while (-not $launchProc.HasExited) {
	$newText = Read-NewText -Path $carlaLogPath -Position ([ref]$carlaLogPosition)
	if (-not [string]::IsNullOrEmpty($newText)) {
		Add-Content -LiteralPath $ueTailPath -Value $newText
		$newLines = @($newText -split "`r?`n")
		$errs = Get-ErrorLines -Lines $newLines
		foreach ($err in $errs) {
			$entry = "[UE] $err"
			$capturedErrors.Add($entry)
			Add-Content -LiteralPath $errorsPath -Value $entry
		}
	}

	$editorRunning = Get-Process UnrealEditor -ErrorAction SilentlyContinue
	if ($editorRunning) {
		if ($null -eq $editorSeenAt) {
			$editorSeenAt = Get-Date
		}
	}
	else {
		$editorSeenAt = $null
	}

	if ($editorSeenAt) {
		$editorUptime = (New-TimeSpan -Start $editorSeenAt -End (Get-Date)).TotalSeconds
		if ($editorUptime -ge $StableEditorSeconds) {
			$monitorStopReason = "editor-stable"
			break
		}
	}

	$totalMonitorMinutes = (New-TimeSpan -Start $monitorStart -End (Get-Date)).TotalMinutes
	if ($totalMonitorMinutes -ge $MaxMonitorMinutes) {
		$monitorStopReason = "max-monitor-time"
		break
	}

	Start-Sleep -Milliseconds $PollIntervalMs
}

if (-not $launchProc.HasExited) {
	$launchWasForceStopped = $true
	Stop-Process -Id $launchProc.Id -Force -ErrorAction SilentlyContinue
}

$launchProc.Refresh()

$editorRunningFinal = [bool](Get-Process UnrealEditor -ErrorAction SilentlyContinue)
$effectiveExitCode = $launchProc.ExitCode
if ($launchWasForceStopped -and $editorRunningFinal) {
	$effectiveExitCode = 0
}
elseif ($null -eq $effectiveExitCode) {
	$effectiveExitCode = 1
}

for ($i = 0; $i -lt $PostExitSettleSeconds; $i++) {
	$newText = Read-NewText -Path $carlaLogPath -Position ([ref]$carlaLogPosition)
	if (-not [string]::IsNullOrEmpty($newText)) {
		Add-Content -LiteralPath $ueTailPath -Value $newText
		$newLines = @($newText -split "`r?`n")
		$errs = Get-ErrorLines -Lines $newLines
		foreach ($err in $errs) {
			$entry = "[UE] $err"
			$capturedErrors.Add($entry)
			Add-Content -LiteralPath $errorsPath -Value $entry
		}
	}

	Start-Sleep -Milliseconds 1000
}

$cmakeOutLines = @()
$cmakeErrLines = @()
if (Test-Path -LiteralPath $cmakeOutPath) {
	$cmakeOutLines = Get-Content -LiteralPath $cmakeOutPath
}
if (Test-Path -LiteralPath $cmakeErrPath) {
	$cmakeErrLines = Get-Content -LiteralPath $cmakeErrPath
}

$cmakeOutErrors = Get-ErrorLines -Lines $cmakeOutLines
$cmakeErrErrors = Get-ErrorLines -Lines $cmakeErrLines

foreach ($line in $cmakeOutErrors) {
	$entry = "[CMAKE-STDOUT] $line"
	$capturedErrors.Add($entry)
	Add-Content -LiteralPath $errorsPath -Value $entry
}

foreach ($line in $cmakeErrErrors) {
	$entry = "[CMAKE-STDERR] $line"
	$capturedErrors.Add($entry)
	Add-Content -LiteralPath $errorsPath -Value $entry
}

$summaryLines = @(
	"SessionRoot=$sessionRoot",
	"LaunchExitCode=$effectiveExitCode",
	"MonitorStopReason=$monitorStopReason",
	"LaunchProcessForceStopped=$launchWasForceStopped",
	"CarlaLogPath=$carlaLogPath",
	"CapturedErrorCount=$($capturedErrors.Count)",
	"ErrorsLog=$errorsPath",
	"CMakeStdout=$cmakeOutPath",
	"CMakeStderr=$cmakeErrPath",
	"UELiveTail=$ueTailPath"
)

Set-Content -LiteralPath $summaryPath -Value $summaryLines

Write-Host "Launch monitoring complete."
Write-Host "Exit code: $effectiveExitCode"
Write-Host "Errors captured: $($capturedErrors.Count)"
Write-Host "Summary: $summaryPath"

if ($effectiveExitCode -ne 0) {
	exit $effectiveExitCode
}
