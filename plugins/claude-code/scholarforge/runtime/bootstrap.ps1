# Prepares the private Python of the ScholarForge runtime on Windows (called by scholarforge.cmd).
# Source and SHA-256 come from python.lock.
#
#   bootstrap.ps1 -Root <dir>          download only; every message goes to stderr
#   bootstrap.ps1 -Root <dir> -Relay   first MCP start: while Python downloads, answer the MCP handshake
#                                      (server/discover, initialize, tools/list, ping) from handshake\*.json,
#                                      then start proxy.py and relay stdin/stdout to it unchanged.
#
# MCP clients allow about 30 s for the handshake; the relay keeps a slow first download from exceeding it.
# In relay mode stdout carries the MCP protocol: nothing else may be written to it.
param([Parameter(Mandatory = $true)][string]$Root, [switch]$Relay)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Say([string]$Message) { [Console]::Error.WriteLine("[scholarforge-bootstrap] $Message") }

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$table = @{}
foreach ($line in (Get-Content -LiteralPath (Join-Path $here 'python.lock'))) {
    if (-not $line -or $line.StartsWith('#')) { continue }
    $parts = $line.Trim() -split '\s+'
    $table[$parts[0]] = $parts
}
$version = $table['version'][1]
$arch = $env:PROCESSOR_ARCHITECTURE
if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }
$target = if ($arch -eq 'ARM64') { 'aarch64-pc-windows-msvc' } else { 'x86_64-pc-windows-msvc' }
$archive = $table[$target][1]
$expected = $table[$target][2].ToLowerInvariant()
$url = $table['base'][1] + '/' + $archive.Replace('+', '%2B')
$dest = Join-Path $Root "python-$version"
$python = Join-Path $dest 'python.exe'
$work = Join-Path $Root "python-$version.download"
$file = Join-Path $work $archive

function Start-Download {
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    Say "downloading Python $version for ScholarForge (one-time, about 22 MB)"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $client = New-Object Net.WebClient
    $client.Headers.Add('User-Agent', 'ScholarForge-bootstrap')
    return $client.DownloadFileTaskAsync([Uri]$url, $file)
}

# Children get their own (closed) stdin and stdout: on Windows a child that inherits the MCP pipe, on which
# this process has a pending read, blocks at start-up until the next message arrives.
function Invoke-Quietly([string]$Program, [string]$Arguments) {
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $Program
    $info.Arguments = $Arguments
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    $info.RedirectStandardOutput = $true
    $proc = [Diagnostics.Process]::Start($info)
    $proc.StandardInput.Close()
    [void]$proc.StandardOutput.ReadToEnd()
    $proc.WaitForExit()
    return $proc.ExitCode
}

function Complete-Install([Threading.Tasks.Task]$Download) {
    try { $Download.Wait() } catch { throw $Download.Exception.GetBaseException() }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { throw "checksum mismatch for ${archive}: expected $expected, got $actual" }
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    if (-not (Test-Path -LiteralPath $tar)) { $tar = 'tar.exe' }
    $code = Invoke-Quietly $tar ('-xzf "' + $file + '" -C "' + $work + '"')
    if ($code -ne 0) { throw "could not unpack $archive (tar exit code $code)" }
    if (-not (Test-Path -LiteralPath (Join-Path $work 'python\python.exe'))) { throw "$archive did not contain python\python.exe" }
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
    Move-Item -LiteralPath (Join-Path $work 'python') -Destination $dest
    Remove-Item -LiteralPath $work -Recurse -Force
    if ((Invoke-Quietly $python '-c "import sys"') -ne 0) { throw "the downloaded Python does not start ($python)" }
    Say "Python $version ready in $dest"
}

# --------------------------------------------------------------------------- MCP relay (first start only)
$utf8 = New-Object Text.UTF8Encoding($false)
$stdin = $null
$stdout = $null
$pending = New-Object 'Collections.Generic.List[byte[]]'
$answered = New-Object 'Collections.Generic.List[string]'
$partial = New-Object IO.MemoryStream
$buffer = New-Object byte[] 65536
$script:readTask = $null
$script:eof = $false
$script:protocol = $null
$handshake = Join-Path $here 'handshake'
$answers = @{}
$fallback = $null

function Send-Bytes([byte[]]$Bytes) { $stdout.Write($Bytes, 0, $Bytes.Length) }

function Send-Result([string]$IdJson, [string]$ResultFile) {
    Send-Bytes ($utf8.GetBytes('{"jsonrpc":"2.0","id":' + $IdJson + ',"result":'))
    Send-Bytes ([IO.File]::ReadAllBytes((Join-Path $handshake $ResultFile)))
    Send-Bytes ($utf8.GetBytes("}`n"))
    $stdout.Flush()
    $answered.Add($IdJson)
}

function Send-Text([string]$Json, [string]$IdJson) {
    Send-Bytes ($utf8.GetBytes($Json + "`n"))
    $stdout.Flush()
    $answered.Add($IdJson)
}

function Receive-Line([byte[]]$Line) {
    $pending.Add($Line)
    try { $msg = ConvertFrom-Json ($utf8.GetString($Line)) } catch { return }
    if ($null -eq $msg -or $null -eq $msg.method -or $null -eq $msg.PSObject.Properties['id']) { return }
    $id = $msg.id
    $idJson = if ($id -is [string]) { ConvertTo-Json $id -Compress } else { [string]$id }
    switch ($msg.method) {
        'server/discover' {
            Send-Text ('{"jsonrpc":"2.0","id":' + $idJson + ',"error":{"code":-32601,"message":"Method not found: server/discover"}}') $idJson
        }
        'initialize' {
            $requested = [string]$msg.params.protocolVersion
            $script:protocol = if ($answers.ContainsKey($requested)) { $answers[$requested] } else { $fallback }
            Send-Result $idJson "$($script:protocol)-initialize.json"
        }
        'tools/list' {
            $v = if ($script:protocol) { $script:protocol } else { $fallback }
            Send-Result $idJson "$v-tools.json"
        }
        'ping' { Send-Text ('{"jsonrpc":"2.0","id":' + $idJson + ',"result":{}}') $idJson }
    }
}

function Receive-Bytes([int]$Count) {
    for ($i = 0; $i -lt $Count; $i++) {
        $b = $buffer[$i]
        if ($b -ne 10) { $partial.WriteByte($b); continue }
        $line = $partial.ToArray()
        $partial.SetLength(0)
        if ($line.Length -gt 0 -and $line[$line.Length - 1] -eq 13) { $line = [byte[]]($line[0..($line.Length - 2)]) }
        if ($line.Length -gt 0) { Receive-Line $line }
    }
}

function Wait-WhileAnswering([Threading.Tasks.Task]$Download) {
    while (-not $Download.IsCompleted) {
        if ($script:eof) { [void]$Download.Wait(250); continue }
        [void][Threading.Tasks.Task]::WaitAny([Threading.Tasks.Task[]]@($script:readTask, $Download), 250)
        if ($script:readTask.IsCompleted) {
            $n = $script:readTask.Result
            if ($n -le 0) { $script:eof = $true }
            else {
                Receive-Bytes $n
                $script:readTask = $stdin.ReadAsync($buffer, 0, $buffer.Length)
            }
        }
    }
}

function Start-ProxyAndRelay {
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $python
    $info.Arguments = '-I -X utf8 "' + (Join-Path $here 'proxy.py') + '"'
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    $info.RedirectStandardOutput = $true
    $info.EnvironmentVariables['SCHOLARFORGE_PROXY_ANSWERED'] = '[' + ($answered -join ',') + ']'
    $proc = [Diagnostics.Process]::Start($info)
    $toProxy = $proc.StandardInput.BaseStream
    $fromProxy = $proc.StandardOutput.BaseStream.CopyToAsync($stdout)
    foreach ($line in $pending) {
        $toProxy.Write($line, 0, $line.Length)
        $toProxy.WriteByte(10)
    }
    if ($partial.Length -gt 0) { $rest = $partial.ToArray(); $toProxy.Write($rest, 0, $rest.Length) }
    $toProxy.Flush()
    while (-not $script:eof) {
        $n = $script:readTask.Result
        if ($n -le 0) { break }
        $toProxy.Write($buffer, 0, $n)
        $toProxy.Flush()
        $script:readTask = $stdin.ReadAsync($buffer, 0, $buffer.Length)
    }
    $toProxy.Close()
    $proc.WaitForExit()
    [void]$fromProxy.Wait(5000)
    return $proc.ExitCode
}

# --------------------------------------------------------------------------- main
try {
    New-Item -ItemType Directory -Force -Path $Root | Out-Null
    # An open file handle is the lock: Windows releases it when this process ends, even if it is killed.
    $lockPath = Join-Path $Root '.python-download.lock'
    $lock = $null
    $deadline = (Get-Date).AddMinutes(15)
    while (-not $lock) {
        try { $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None') }
        catch {
            if ((Get-Date) -gt $deadline) { throw 'another ScholarForge start is still downloading Python' }
            Start-Sleep -Milliseconds 500
        }
    }
    try {
        if ($Relay) {
            foreach ($line in (Get-Content -LiteralPath (Join-Path $handshake 'answers.txt'))) {
                $parts = $line.Trim() -split '\s+'
                if ($parts[0] -eq 'fallback') { $fallback = $parts[1] } elseif ($parts.Length -eq 2) { $answers[$parts[0]] = $parts[1] }
            }
            $stdin = [Console]::OpenStandardInput()
            $stdout = [Console]::OpenStandardOutput()
            $script:readTask = $stdin.ReadAsync($buffer, 0, $buffer.Length)
        }
        if (-not (Test-Path -LiteralPath $python)) {
            $download = Start-Download
            if ($Relay) { Wait-WhileAnswering $download }
            Complete-Install $download
        }
    }
    finally { $lock.Close() }
    if (-not $Relay) { exit 0 }
    if ($script:eof) { exit 0 }  # the client left during the download; Python is ready for the next start
    exit (Start-ProxyAndRelay)
}
catch {
    Say ('could not prepare Python: ' + $_.Exception.Message)
    Say 'Check the internet connection (github.com must be reachable) and start the session again.'
    exit 1
}
