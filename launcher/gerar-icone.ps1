Add-Type -AssemblyName System.Drawing
$size = 256
$bitmap = New-Object System.Drawing.Bitmap $size, $size
$g = [System.Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode = "AntiAlias"
$g.TextRenderingHint = "AntiAliasGridFit"
$g.Clear([System.Drawing.Color]::Transparent)

$center = $size / 2
$points = 0..5 | ForEach-Object {
  $angle = [Math]::PI / 180 * (60 * $_ - 90)
  New-Object System.Drawing.PointF ($center + 120 * [Math]::Cos($angle)), ($center + 120 * [Math]::Sin($angle))
}
$g.FillPolygon((New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 92, 58, 150))), $points)
$edge = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(255, 214, 190, 255)), 6
$g.DrawPolygon($edge, $points)

$inner = 0, 2, 4 | ForEach-Object { $points[$_] }
$thin = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(160, 214, 190, 255)), 3
$g.DrawPolygon($thin, $inner)
foreach ($i in 0, 2, 4) { $g.DrawLine($thin, $points[$i], (New-Object System.Drawing.PointF $center, $center)) }

$font = New-Object System.Drawing.Font "Georgia", 64, ([System.Drawing.FontStyle]::Bold), ([System.Drawing.GraphicsUnit]::Pixel)
$format = New-Object System.Drawing.StringFormat
$format.Alignment = "Center"
$format.LineAlignment = "Center"
$g.DrawString("20", $font, [System.Drawing.Brushes]::White, (New-Object System.Drawing.RectangleF 0, 96, $size, 64), $format)
$g.Dispose()

$png = New-Object System.IO.MemoryStream
$bitmap.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
$bytes = $png.ToArray()

$out = New-Object System.IO.MemoryStream
$writer = New-Object System.IO.BinaryWriter $out
$writer.Write([UInt16]0); $writer.Write([UInt16]1); $writer.Write([UInt16]1)
$writer.Write([byte]0); $writer.Write([byte]0); $writer.Write([byte]0); $writer.Write([byte]0)
$writer.Write([UInt16]1); $writer.Write([UInt16]32)
$writer.Write([UInt32]$bytes.Length); $writer.Write([UInt32]22)
$writer.Write($bytes)
[System.IO.File]::WriteAllBytes((Join-Path $PSScriptRoot "mesa-do-mestre.ico"), $out.ToArray())
