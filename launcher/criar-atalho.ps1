$root = Split-Path -Parent $PSScriptRoot
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Mesa do Mestre.lnk"))
$shortcut.TargetPath = Join-Path $root "Mesa do Mestre.bat"
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = Join-Path $PSScriptRoot "mesa-do-mestre.ico"
$shortcut.WindowStyle = 7
$shortcut.Description = "Mesa do Mestre - apoio ao mestre de D&D"
$shortcut.Save()
