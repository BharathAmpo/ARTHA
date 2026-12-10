param([string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")))

$root = [IO.Path]::GetFullPath($ProjectRoot)
$dashboard = Join-Path $root "dashboard-site\dist"
$processed = Join-Path $root "data\processed\nifty500"
$benchmarks = Join-Path $root "data\benchmarks"

function Merge-CsvFiles {
    param([string]$First, [string]$Second, [string]$Destination)
    foreach ($source in @($First, $Second)) {
        if (-not [IO.File]::Exists($source)) { throw "Missing source file: $source" }
    }
    $parent = [IO.Path]::GetDirectoryName($Destination)
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $temporary = "$Destination.tmp"
    $writer = [IO.StreamWriter]::new($temporary, $false, [Text.UTF8Encoding]::new($false))
    try {
        $expectedHeader = $null
        foreach ($source in @($First, $Second)) {
            $reader = [IO.StreamReader]::new($source)
            try {
                $header = $reader.ReadLine()
                if ($null -eq $expectedHeader) {
                    $expectedHeader = $header
                    $writer.WriteLine($header)
                } elseif ($header -ne $expectedHeader) {
                    throw "CSV schemas differ: $First and $Second"
                }
                while (($line = $reader.ReadLine()) -ne $null) { $writer.WriteLine($line) }
            } finally { $reader.Dispose() }
        }
    } finally { $writer.Dispose() }
    Move-Item -LiteralPath $temporary -Destination $Destination -Force
}

$snapshotBackup = Join-Path $dashboard "data_2025-12-08_to_2026-12-04.json"
if (-not (Test-Path -LiteralPath $snapshotBackup)) {
    Copy-Item -LiteralPath (Join-Path $dashboard "data.json") -Destination $snapshotBackup
}
$stocksBackup = Join-Path $dashboard "stocks_2025-12-08_to_2026-12-04"
if (-not (Test-Path -LiteralPath $stocksBackup)) {
    Copy-Item -LiteralPath (Join-Path $dashboard "stocks") -Destination $stocksBackup -Recurse
}

Merge-CsvFiles `
    (Join-Path $processed "nifty500_2021-12-01_to_2025-12-07_point_in_time.adjusted.csv") `
    (Join-Path $processed "2025-12-08_to_2026-12-04_point_in_time.adjusted.csv") `
    (Join-Path $processed "nifty500_2021-12-01_to_2026-12-04_point_in_time.adjusted.csv")

Merge-CsvFiles `
    (Join-Path $benchmarks "2021-12-01_to_2025-12-07.csv") `
    (Join-Path $benchmarks "2025-12-08_to_2026-12-04.csv") `
    (Join-Path $benchmarks "2021-12-01_to_2026-12-04.csv")

Write-Output "Prepared versioned dashboard backups and combined five-year inputs."
