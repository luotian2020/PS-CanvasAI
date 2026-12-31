# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
[CmdletBinding(SupportsShouldProcess)]
param([string]$PhotoshopDir)

$ErrorActionPreference = 'Stop'
$pluginId = 'local.canvasai.photoshop'
$source = Join-Path (Split-Path $PSScriptRoot -Parent) 'panel'
$files = 'index.html', 'panel.js', 'manifest.json'

function Assert-Panel([string]$Folder) {
    $manifest = Join-Path $Folder 'manifest.json'
    $info = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($info.id -ne $pluginId) { throw "Unexpected plugin ID in $Folder" }
}

if (-not $PhotoshopDir) {
    $adobe = Join-Path $env:ProgramFiles 'Adobe'
    $found = @(Get-ChildItem -LiteralPath $adobe -Directory -Filter 'Adobe Photoshop *' |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'Photoshop.exe') -PathType Leaf })
    if ($found.Count -ne 1) { throw 'Specify one Photoshop installation with -PhotoshopDir. See README.md.' }
    $PhotoshopDir = $found[0].FullName
}
if (-not (Test-Path -LiteralPath (Join-Path $PhotoshopDir 'Photoshop.exe') -PathType Leaf)) {
    throw 'Photoshop.exe not found. Check -PhotoshopDir.'
}
$plugins = Join-Path $PhotoshopDir 'Plug-ins'
if (-not (Test-Path -LiteralPath $plugins -PathType Container)) { throw 'Plug-ins directory not found.' }
$target = Join-Path $plugins $pluginId
Assert-Panel $source
if (Test-Path -LiteralPath $target) {
    if ((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Refusing to update a linked plugin folder.'
    }
    Assert-Panel $target
}
foreach ($name in $files) {
    $from = Join-Path $source $name
    $to = Join-Path $target $name
    if (-not (Test-Path -LiteralPath $from -PathType Leaf)) { throw "Missing $from" }
    if (Test-Path -LiteralPath $to) {
        $item = Get-Item -LiteralPath $to -Force
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Invalid destination: $to"
        }
    }
}
if ($PSCmdlet.ShouldProcess($target, 'Install or update the three Canvas AI panel files')) {
    [IO.Directory]::CreateDirectory($target) | Out-Null
    foreach ($name in $files) {
        $from = Join-Path $source $name
        $to = Join-Path $target $name
        Copy-Item -LiteralPath $from -Destination $to -ErrorAction Stop
        if ((Get-FileHash -LiteralPath $from).Hash -ne (Get-FileHash -LiteralPath $to).Hash) {
            throw "Verification failed: $name"
        }
    }
    Write-Host "Installed: $target. Restart Photoshop to load the panel."
}
