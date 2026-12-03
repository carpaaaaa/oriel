$ErrorActionPreference = 'Stop'

# Oriel's own installer for the current user, run silently. The file isn't in
# this package: it is downloaded from the release and checked against its
# SHA-256 (also in SHA256SUMS.txt beside it).
$version = '0.1.41'
$x64 = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-x64.exe"; Checksum = 'dc927185cefe07137682dacddc4c94fd386726e17962d35f5c6b56ae4d4b8b0f' }
$arm = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-arm64.exe"; Checksum = 'a4f53d239b30ab1ae7f03d1f45a4ddf3d1ff50f345dc4a0c3f618df51636b02b' }

# A Snapdragon PC gets the ARM installer, any other 64-bit PC the x64 one.
$isArm = ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') -or ($env:PROCESSOR_ARCHITEW6432 -eq 'ARM64')
$installer = if ($isArm) { $arm } else { $x64 }

$packageArgs = @{
  packageName    = $env:ChocolateyPackageName
  fileType       = 'exe'
  url64bit       = $installer.Url
  checksum64     = $installer.Checksum
  checksumType64 = 'sha256'
  silentArgs     = '/S /currentuser'
  validExitCodes = @(0)
}

Install-ChocolateyPackage @packageArgs
