$ErrorActionPreference = 'Stop'

# Oriel's own installer for the current user, run silently. The file isn't in
# this package: it is downloaded from the release and checked against its
# SHA-256 (also in SHA256SUMS.txt beside it).
$version = '0.1.43'
$x64 = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-x64.exe"; Checksum = '47aca6ad811b226f75edf0d85798f795aaf49f5a9ed44d00ca300243c10e6178' }
$arm = @{ Url = "https://github.com/carpaaaaa/oriel/releases/download/v$version/Oriel-Setup-$version-arm64.exe"; Checksum = '356b915d524048177a3def5a1f1cb140a0e7072ef560d39511c17df4ede41d2e' }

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
