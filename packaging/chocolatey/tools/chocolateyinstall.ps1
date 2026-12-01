$ErrorActionPreference = 'Stop'

# Oriel's own installer for the current user, run silently. The file isn't in
# this package: it is downloaded from the release and checked against its
# SHA-256 (also in SHA256SUMS.txt beside it).
$version = '0.1.38'
$x64 = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-x64.exe"; Checksum = '1d15bb746fadcdb1d62d092168a7494b4f88e3fec1280c8b43540e4ccf1e35eb' }
$arm = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-arm64.exe"; Checksum = 'e19652691d02eb08a79cd3859a78793bf42478cc27e0e60b57198bc800539475' }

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
