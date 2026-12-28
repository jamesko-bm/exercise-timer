# Blender 장면 생성 -> 검사 -> preview/final 렌더 -> MP4/poster/manifest -> 검증
# 사용: powershell -ExecutionPolicy Bypass -File scripts\build-assets.ps1 [-Preview] [-Blender <blender.exe>]
# 주의: blender\scenes, blender\renders, public\assets\exercises 의 생성물을 다시 만듭니다.
param(
    [switch]$Preview,
    [string]$Blender = $env:BLENDER_EXE
)
# PowerShell 은 함수 인수의 -- 를 제거하므로 반드시 '--' 로 따옴표 처리한다.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Blender) {
    $found = Get-ChildItem "$env:ProgramFiles\Blender Foundation\*\blender.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName | Select-Object -Last 1
    if ($found) { $Blender = $found.FullName }
}
if (-not $Blender -or -not (Test-Path $Blender)) { throw 'Blender 를 찾지 못했습니다. -Blender 로 경로를 지정하세요.' }
Set-Location $root

function Invoke-Blender {
    & $Blender -b @args
    if ($LASTEXITCODE -ne 0) { throw "Blender 실패(exit $LASTEXITCODE): $args" }
}

Invoke-Blender --factory-startup --python-exit-code 1 --python blender\scripts\build_avatar.py '--' --force
Invoke-Blender blender\scenes\avatar_base.blend --python-exit-code 1 --python blender\scripts\validate_scene.py
foreach ($id in 'leg-extension', 'chest-press', 'lat-pulldown', 'squat', 'bench-press', 'pull-up', 'running') {
    $script = 'blender\scripts\build_' + $id.Replace('-', '_') + '.py'
    Invoke-Blender --factory-startup --python-exit-code 1 --python $script '--' --force
    Invoke-Blender "blender\scenes\$id.blend" --python-exit-code 1 --python blender\scripts\validate_scene.py
    $quality = if ($Preview) { 'preview' } else { 'final' }
    Invoke-Blender "blender\scenes\$id.blend" --python-exit-code 1 --python blender\scripts\render_exercise.py '--' --exercise $id --quality $quality --force
    if (-not $Preview) {
        foreach ($view in 1..7) {
            Invoke-Blender "blender\scenes\$id.blend" --python-exit-code 1 --python blender\scripts\render_exercise.py '--' --exercise $id --quality final --view $view --force
        }
    }
}
if (-not $Preview) {
    node scripts\package-assets.mjs
    if ($LASTEXITCODE -ne 0) { throw '패키징 실패' }
    node scripts\validate-assets.mjs
    if ($LASTEXITCODE -ne 0) { throw '에셋 검증 실패' }
}
